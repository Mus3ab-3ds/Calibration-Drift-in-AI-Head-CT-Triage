"""Post-hoc neck sensitivity check (user item 6). Descriptive only.

Retrain the heads with the frozen recipe after removing neck slabs, then score internal and shifted.
Neck = slabs more than 4 slabs (20 mm) below the lowest slab detected as brain. The margin keeps the
skull base and cerebellum, which the brain detector misses. Compared with the preregistered model.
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

from metrics import apply_platt, bootstrap, fit_platt
from train_head import fit, predict, select_slabs

MARGIN = 4
OUT, RESULTS = ROOT / "outputs", ROOT / "results"


def main():
    recipe = json.loads((OUT / "recipe.json").read_text())
    splits = pd.read_csv(ROOT / "data/splits.csv")
    neck = pd.read_csv(RESULTS / "slab_neck_per_study.csv").set_index("study_uid").neck_slabs
    bags, removed = {}, []
    for u in splits.study_uid:
        f = np.load(ROOT / "data/features" / f"{u}.npz")
        start = max(0, int(neck[u]) - MARGIN)  # slabs are ordered from low z (neck) upward
        removed.append(start)
        keep = start + select_slabs(f["tissue"][start:], recipe["threshold"], recipe["max_slabs"])
        bags[u] = f["features"][keep].astype(np.float32)
    print("neck slabs removed per study: median", np.median(removed), "max", max(removed))

    tr, va = splits[splits.split == "train"], splits[splits.split == "val"]
    stack = np.concatenate([bags[u] for u in tr.study_uid])
    mean, std = stack.mean(0), stack.std(0) + 1e-6
    tx = lambda ids: [torch.from_numpy((bags[u] - mean) / std) for u in ids]
    sets = {"val": va, "internal": splits[splits.split == "test"], "shifted": splits[splits.split == "shifted"]}
    xs = {k: tx(v.study_uid) for k, v in sets.items()}
    logits = {k: 0 for k in sets}
    for seed in recipe["seeds"]:
        m, _, _ = fit(tx(tr.study_uid), tr.hemorrhage.to_numpy(), xs["val"], va.hemorrhage.to_numpy(), recipe["lr"], recipe["k"], seed)
        for k in sets:
            logits[k] = logits[k] + predict(m, xs[k]) / len(recipe["seeds"])
    ab = fit_platt(logits["val"], va.hemorrhage.to_numpy())
    pre = pd.read_csv(RESULTS / "sealed_headline.csv").set_index("set")
    rows = []
    for k in ("internal", "shifted"):
        mt = bootstrap(sets[k].hemorrhage.to_numpy(), apply_platt(logits[k], ab))
        rows.append({"set": k, "preregistered_auc": pre.loc[k, "auc"], "auc_without_neck": f"{mt['auc'][0]:.3f} [{mt['auc'][1]:.3f}, {mt['auc'][2]:.3f}]",
                     "preregistered_ece": pre.loc[k, "ece"], "ece_without_neck": f"{mt['ece'][0]:.3f} [{mt['ece'][1]:.3f}, {mt['ece'][2]:.3f}]"})
    r = pd.DataFrame(rows)
    r.to_csv(RESULTS / "posthoc_neck_sensitivity.csv", index=False)
    print(r.to_string(index=False))


if __name__ == "__main__":
    main()
