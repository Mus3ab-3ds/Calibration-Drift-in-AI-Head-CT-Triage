"""Leave-one-maker-out cross-validation (PREREGISTRATION.md deviation 3). Secondary and descriptive.

For each maker: train heads on the other three makers with the frozen recipe, using 15% of those
studies (stratified) for early stopping and Platt scaling, then score the held-out maker.
Runs after the sealed scoring, so it cannot change any preregistered verdict.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

from metrics import apply_platt, bootstrap, fit_platt
from train_head import fit, predict, select_slabs

OUT, RESULTS = ROOT / "outputs", ROOT / "results"


def main():
    recipe = json.loads((OUT / "recipe.json").read_text())
    splits = pd.read_csv(ROOT / "data/splits.csv")
    bags = {}
    for u in splits.study_uid:
        f = np.load(ROOT / "data/features" / f"{u}.npz")
        bags[u] = f["features"][select_slabs(f["tissue"], recipe["threshold"], recipe["max_slabs"])].astype(np.float32)

    rows = []
    for maker in sorted(splits.maker.unique()):
        held = splits[splits.maker == maker]
        rest = splits[splits.maker != maker]
        tr, va = train_test_split(rest, test_size=0.15, stratify=rest.hemorrhage, random_state=42)
        stack = np.concatenate([bags[u] for u in tr.study_uid])
        mean, std = stack.mean(0), stack.std(0) + 1e-6
        tx = lambda ids: [torch.from_numpy((bags[u] - mean) / std) for u in ids]
        train_x, val_x, held_x = tx(tr.study_uid), tx(va.study_uid), tx(held.study_uid)
        val_logit, held_logit, seed_auc = 0, 0, []
        for seed in recipe["seeds"]:
            m, _, _ = fit(train_x, tr.hemorrhage.to_numpy(), val_x, va.hemorrhage.to_numpy(), recipe["lr"], recipe["k"], seed)
            v, h = predict(m, val_x), predict(m, held_x)
            val_logit, held_logit = val_logit + v / len(recipe["seeds"]), held_logit + h / len(recipe["seeds"])
            seed_auc.append(roc_auc_score(held.hemorrhage, h))
        ab = fit_platt(val_logit, va.hemorrhage.to_numpy())
        m = bootstrap(held.hemorrhage.to_numpy(), apply_platt(held_logit, ab))
        rows.append({"held_out_maker": maker, "studies": len(held), "bleeds": int(held.hemorrhage.sum()),
                     "train_studies": len(tr), **{k: f"{v[0]:.3f} [{v[1]:.3f}, {v[2]:.3f}]" for k, v in m.items() if k in ("auc", "ece", "brier", "slope", "intercept")},
                     "seed_auc_min_max": f"{min(seed_auc):.3f}-{max(seed_auc):.3f}"})
        print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(RESULTS / "leave_one_maker_out.csv", index=False)


if __name__ == "__main__":
    main()
