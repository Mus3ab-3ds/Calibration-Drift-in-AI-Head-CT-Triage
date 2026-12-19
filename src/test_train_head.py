"""Smoke test for train_head.py on synthetic features. Numbers here are not results.

Bleed studies get a planted signal in 3 slabs. Only train and validation files exist, so the test
also fails if the script tries to read a sealed study.
"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import numpy as np
import pandas as pd

import train_head

rng = np.random.default_rng(0)
splits = pd.read_csv(ROOT / "data/splits.csv")
open_rows = splits[splits.split.isin(["train", "val"])]
with tempfile.TemporaryDirectory() as tmp:
    feat = Path(tmp) / "features"
    feat.mkdir()
    for r in open_rows.itertuples():
        n = int(rng.integers(34, 54))
        x = rng.normal(0, 1, (n, 2048)).astype(np.float16)
        if r.hemorrhage:
            x[rng.choice(n, 3, replace=False), :20] += 1.5  # planted signal
        tissue = np.r_[np.zeros(2), np.full(n - 2, 0.4)]  # two empty slabs per study
        np.savez_compressed(feat / f"{r.study_uid}.npz", features=x, z=np.arange(n) * 5.0, tissue=tissue)
    train_head.CFG["preprocess"]["empty_tissue_threshold"] = 0.05
    train_head.H.update({"lr_grid": [0.001], "k_grid": [1, 3], "seeds": [0, 1], "max_epochs": 30, "patience": 5})
    out = Path(tmp) / "out"
    sys.argv = ["train_head", "--features", str(feat), "--out", str(out)]
    train_head.main()
    search = pd.read_csv(out / "recipe_search.csv")
    val = pd.read_csv(out / "logits_val_seed0.csv")
    assert set(val.study_uid) <= set(open_rows[open_rows.split == "val"].study_uid)
    assert search.val_auc.max() > 0.8, "planted signal not learned"
    assert len(train_head.select_slabs(np.array([0, 0.3, 0.3, 0.3]), 0.05, 2)) == 2
    print("SMOKE TEST PASSED (synthetic, not results). best val AUC", round(search.val_auc.max(), 3))
