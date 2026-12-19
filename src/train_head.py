"""Train the small head on frozen ResNet50 slab features (brief section 4, step 3).

Each slab gets a logit from one linear layer; the study logit is the mean of its top-k slab logits.
The recipe (learning rate, k) is chosen on validation only. The sealed sets are never loaded here.
Outputs: outputs/recipe.json, outputs/head_seed*.pt, outputs/logits_{train,val}_seed*.csv.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / ".pydeps")]

import numpy as np
import pandas as pd
import torch
import yaml
from sklearn.metrics import roc_auc_score

CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
H = CFG["head"]
OPEN_SPLITS = ("train", "val")  # the only splits this script may load


def select_slabs(tissue, threshold, cap):
    """Drop nearly empty slabs, then keep at most `cap`, evenly spaced along z."""
    keep = np.flatnonzero(tissue >= threshold)
    if len(keep) == 0:
        keep = np.arange(len(tissue))
    if len(keep) > cap:
        keep = keep[np.linspace(0, len(keep) - 1, cap).round().astype(int)]
    return keep


def load(feature_dir, splits, threshold, cap):
    """Feature bags for train and validation studies only."""
    bags, labels, ids, split = [], [], [], []
    for r in splits[splits.split.isin(OPEN_SPLITS)].itertuples():
        f = np.load(Path(feature_dir) / f"{r.study_uid}.npz")
        keep = select_slabs(f["tissue"], threshold, cap)
        bags.append(f["features"][keep].astype(np.float32))
        labels.append(r.hemorrhage)
        ids.append(r.study_uid)
        split.append(r.split)
    return bags, np.array(labels), np.array(ids), np.array(split)


class TopKHead(torch.nn.Module):
    """Linear slab scorer; study logit = mean of the k highest slab logits."""

    def __init__(self, dim, k):
        super().__init__()
        self.k = k
        self.linear = torch.nn.Linear(dim, 1)

    def forward(self, bags):
        out = []
        for x in bags:
            s = self.linear(x).squeeze(1)
            out.append(torch.topk(s, min(self.k, len(s))).values.mean())
        return torch.stack(out)


def to_tensors(bags, mean, std):
    return [torch.from_numpy((b - mean) / std) for b in bags]


def fit(train_x, train_y, val_x, val_y, lr, k, seed):
    """Train one head; stop when validation loss has not improved for `patience` epochs."""
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    model = TopKHead(train_x[0].shape[1], k)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=H["weight_decay"])
    # Weighted loss: bleeds count as much in total as normals.
    pos_weight = torch.tensor((train_y == 0).sum() / max(1, (train_y == 1).sum()), dtype=torch.float32)
    loss_fn = torch.nn.BCEWithLogitsLoss(pos_weight=pos_weight)
    val_loss_fn = torch.nn.BCEWithLogitsLoss()
    yv = torch.tensor(val_y, dtype=torch.float32)
    best, best_state, waited = np.inf, None, 0
    for epoch in range(H["max_epochs"]):
        model.train()
        order = rng.permutation(len(train_x))
        for i in range(0, len(order), H["batch_size"]):
            idx = order[i:i + H["batch_size"]]
            logits = model([train_x[j] for j in idx])
            loss = loss_fn(logits, torch.tensor(train_y[idx], dtype=torch.float32))
            opt.zero_grad()
            loss.backward()
            opt.step()
        model.eval()
        with torch.no_grad():
            v = val_loss_fn(model(val_x), yv).item()
        if v < best - 1e-4:
            best, best_state, waited = v, {n: t.clone() for n, t in model.state_dict().items()}, 0
        else:
            waited += 1
            if waited >= H["patience"]:
                break
    model.load_state_dict(best_state)
    return model, best, epoch + 1


def predict(model, x):
    model.eval()
    with torch.no_grad():
        return model(x).numpy()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--features", default=str(ROOT / "data/features"))
    parser.add_argument("--splits", default=str(ROOT / CFG["paths"]["splits"]))
    parser.add_argument("--out", default=str(ROOT / "outputs"))
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(exist_ok=True)

    splits = pd.read_csv(args.splits)
    threshold = CFG["preprocess"]["empty_tissue_threshold"]
    if threshold is None:
        raise SystemExit("STOP: set preprocess.empty_tissue_threshold from train-split tissue values first")
    bags, y, ids, split = load(args.features, splits, threshold, CFG["preprocess"]["max_slabs"])
    tr, va = split == "train", split == "val"
    # Standardise features with train statistics only.
    stack = np.concatenate([b for b, t in zip(bags, tr) if t])
    mean, std = stack.mean(0), stack.std(0) + 1e-6
    x = to_tensors(bags, mean, std)
    train_x, val_x = [x[i] for i in np.flatnonzero(tr)], [x[i] for i in np.flatnonzero(va)]
    print(f"train {tr.sum()} studies ({y[tr].sum()} bleeds), val {va.sum()} ({y[va].sum()}), slabs per study median {np.median([len(b) for b in bags]):.0f}")

    # Recipe search on validation: learning rate x k, averaged over the seeds.
    grid = []
    for lr in H["lr_grid"]:
        for k in H["k_grid"]:
            aucs, losses = [], []
            for seed in H["seeds"]:
                m, best, _ = fit(train_x, y[tr], val_x, y[va], lr, k, seed)
                aucs.append(roc_auc_score(y[va], predict(m, val_x)))
                losses.append(best)
            grid.append({"lr": lr, "k": k, "val_auc": float(np.mean(aucs)), "val_auc_sd": float(np.std(aucs)), "val_loss": float(np.mean(losses))})
            print(grid[-1], flush=True)
    grid = pd.DataFrame(grid).sort_values(["val_auc", "val_loss"], ascending=[False, True])
    grid.to_csv(out / "recipe_search.csv", index=False)
    best = grid.iloc[0]
    recipe = {"lr": float(best.lr), "k": int(best.k), "threshold": threshold, "max_slabs": CFG["preprocess"]["max_slabs"],
              "weight_decay": H["weight_decay"], "seeds": H["seeds"], "chosen_by": "mean validation AUC across seeds, then validation loss"}

    # Final heads, one per seed, with the chosen recipe.
    for seed in H["seeds"]:
        m, _, epochs = fit(train_x, y[tr], val_x, y[va], recipe["lr"], recipe["k"], seed)
        torch.save({"state": m.state_dict(), "k": recipe["k"], "mean": mean, "std": std}, out / f"head_seed{seed}.pt")
        for name, mask in (("train", tr), ("val", va)):
            xs = [x[i] for i in np.flatnonzero(mask)]
            pd.DataFrame({"study_uid": ids[mask], "hemorrhage": y[mask], "logit": predict(m, xs)}).to_csv(out / f"logits_{name}_seed{seed}.csv", index=False)
        recipe[f"epochs_seed{seed}"] = epochs
    (out / "recipe.json").write_text(json.dumps(recipe, indent=2))
    print("recipe", recipe)


if __name__ == "__main__":
    main()
