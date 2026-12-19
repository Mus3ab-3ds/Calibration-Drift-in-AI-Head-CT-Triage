"""Metadata-only baseline and the scanner x kernel x thickness count table.

Question: how well can the label be predicted from scan settings alone, with no images?
A high AUC would mean an image model could score well by recognising settings, not bleeds.
The test split stays sealed: this script reports train and validation only.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / ".pydeps")]

import numpy as np
import pandas as pd
import yaml
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder

CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
B = CFG["baseline"]
RESULTS = ROOT / CFG["paths"]["results"]
THICK_BINS = [0, 1.0, 1.5, 2.5, 3.5, 100]
THICK_NAMES = ["<1 mm", "1 to <1.5 mm", "1.5 to <2.5 mm", "2.5 to <3.5 mm", ">=3.5 mm"]


def load():
    """One row per study: the series with the most slices (user decision 3a)."""
    splits = pd.read_csv(ROOT / CFG["paths"]["splits"])
    hdr = pd.read_csv(ROOT / CFG["paths"]["audit_raw"] / "series_headers.csv", low_memory=False)
    hdr["SliceThickness"] = pd.to_numeric(hdr.SliceThickness, errors="coerce")
    chosen = hdr.sort_values("n_files").drop_duplicates("study_uid", keep="last")
    d = splits.merge(chosen, on="study_uid", how="left", suffixes=("", "_hdr"))
    d["thickness_group"] = pd.cut(d.SliceThickness, THICK_BINS, labels=THICK_NAMES, right=False).astype(object)
    return d


def bootstrap_auc(y, p, n_boot, seed):
    """Study-level bootstrap 95% CI for AUC."""
    rng = np.random.default_rng(seed)
    y, p, vals = np.asarray(y), np.asarray(p), []
    while len(vals) < n_boot:
        i = rng.integers(0, len(y), len(y))
        if 0 < y[i].sum() < len(y):
            vals.append(roc_auc_score(y[i], p[i]))
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def model():
    prep = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), B["features_categorical"]),
        ("num", SimpleImputer(strategy="median"), B["features_numeric"]),
    ])
    return make_pipeline(prep, LogisticRegression(max_iter=2000, random_state=CFG["seed"]))


def main():
    d = load()
    cols = B["features_categorical"] + B["features_numeric"]
    readable = d.dropna(subset=["Manufacturer", "ConvolutionKernel"]).copy()
    dropped = d[~d.study_uid.isin(readable.study_uid)]

    # Count table over all studies with readable settings.
    keys = ["ManufacturerModelName", "ConvolutionKernel", "thickness_group"]
    counts = readable.fillna({"thickness_group": "unknown"}).groupby(keys).hemorrhage.agg(bleeds="sum", studies="size").reset_index()
    counts["normals"] = counts.studies - counts.bleeds
    counts["both_classes"] = (counts.bleeds > 0) & (counts.normals > 0)
    counts = counts.sort_values("studies", ascending=False)
    counts.to_csv(RESULTS / "audit_group_counts.csv", index=False)

    # Baseline: fit on train; validation is scored once. Test is not touched.
    train = readable[readable.split == "train"]
    val = readable[readable.split == "val"]
    cv = StratifiedKFold(B["cv_folds"], shuffle=True, random_state=CFG["seed"])
    cv_p = cross_val_predict(model(), train[cols], train.hemorrhage, cv=cv, method="predict_proba")[:, 1]
    fitted = model().fit(train[cols], train.hemorrhage)
    val_p = fitted.predict_proba(val[cols])[:, 1]
    rows = []
    for name, y, p in [("train, 5-fold cross-validated", train.hemorrhage, cv_p), ("validation", val.hemorrhage, val_p)]:
        low, high = bootstrap_auc(y, p, B["n_boot"], CFG["seed"])
        rows.append({
            "set": name, "studies": len(y), "bleeds": int(y.sum()),
            "auc": round(roc_auc_score(y, p), 3), "ci_low": round(low, 3), "ci_high": round(high, 3),
        })
    res = pd.DataFrame(rows)
    res.to_csv(RESULTS / "baseline_metadata_auc.csv", index=False)

    print(res.to_string(index=False))
    print("\nstudies dropped, no readable settings:", len(dropped), dropped.hemorrhage.value_counts().to_dict(), dropped.split.value_counts().to_dict())
    print("\ngroups", len(counts), "with both classes", int(counts.both_classes.sum()), "studies in such groups", int(counts[counts.both_classes].studies.sum()), "of", int(counts.studies.sum()))
    for n in (5, 10, 20):
        ok = counts[(counts.bleeds >= n) & (counts.normals >= n)]
        print(f"groups with at least {n} of each class: {len(ok)}, covering {int(ok.studies.sum())} studies")
    print(counts.head(15).to_string(index=False))


if __name__ == "__main__":
    main()
