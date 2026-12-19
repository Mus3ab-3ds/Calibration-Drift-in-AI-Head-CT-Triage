"""Platt scaling on validation only, then validation metrics (amended 2026-11-09).

Score per study = mean of the 3 seed logits (ensemble). Platt scale and bias are fitted on validation logits.
Validation calibration is in-sample for Platt, so it is a sanity check, not a result.
Sealed sets are not loaded here.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import numpy as np
import pandas as pd
import yaml

from metrics import apply_platt, bootstrap, fit_platt

CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
OUT = ROOT / "outputs"


def ensemble(split):
    """Mean logit across seeds for one split, plus each seed's logits."""
    recipe = json.loads((OUT / "recipe.json").read_text())
    frames = [pd.read_csv(OUT / f"logits_{split}_seed{s}.csv").set_index("study_uid") for s in recipe["seeds"]]
    d = frames[0][["hemorrhage"]].copy()
    for s, f in zip(recipe["seeds"], frames):
        d[f"seed{s}"] = f.logit
    d["logit"] = d[[f"seed{s}" for s in recipe["seeds"]]].mean(axis=1)
    return d


def main():
    val = ensemble("val")
    ab = fit_platt(val.logit.to_numpy(), val.hemorrhage.to_numpy())
    if ab[0] <= 0:
        raise SystemExit("STOP: Platt scale is not positive, so it would reverse the ranking")
    (OUT / "platt.json").write_text(json.dumps({"scale": ab[0], "bias": ab[1], "fitted_on": "validation", "score": "mean of seed logits"}, indent=2))
    rows = []
    for name, col in [("ensemble", "logit")] + [(c, c) for c in val.columns if c.startswith("seed")]:
        p = apply_platt(val[col].to_numpy(), ab)
        m = bootstrap(val.hemorrhage.to_numpy(), p, CFG["baseline"]["n_boot"], CFG["seed"])
        rows.append({"score": name, **{k: f"{v[0]:.3f} [{v[1]:.3f}, {v[2]:.3f}]" for k, v in m.items()}})
    res = pd.DataFrame(rows)
    res.to_csv(ROOT / "results/validation_metrics.csv", index=False)
    print(f"Platt scale {ab[0]:.3f}, bias {ab[1]:.3f} (fitted on validation)")
    print(res.to_string(index=False))


if __name__ == "__main__":
    main()
