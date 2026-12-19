"""Contrast-scan check (deviation 7): are contrast-enhanced scans linked to the label?

Source: the radiology report. A sentence counts if it mentions contrast or CT angiography and is not a
recommendation for a future exam. Report text is never saved; only flags are.
An image-based proxy was tried first and rejected: its top-scoring studies were plain non-contrast scans.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import numpy as np
import pandas as pd
from PIL import Image
from scipy.stats import fisher_exact

from audit import REPORT_COL, load_workbooks

CONTRAST = r"контраст|ангиограф|\bкта\b|кт-ангио|болюс"
FUTURE = r"рекоменд|показан|целесообраз|дообслед|для уточнения"


def main():
    clin, _, _ = load_workbooks()
    reports = clin.groupby("study_uid")[REPORT_COL].agg(lambda s: " . ".join(sorted(set(s.dropna().astype(str)))))
    splits = pd.read_csv(ROOT / "data/splits.csv")
    rows = []
    for r in splits.itertuples():
        text = reports.get(r.study_uid, "").lower()
        hits = [c for c in re.split(r"[.;\n]", text) if re.search(CONTRAST, c)]
        done = [c for c in hits if not re.search(FUTURE, c)]
        rows.append({"study_uid": r.study_uid, "hemorrhage": r.hemorrhage, "maker": r.maker, "split": r.split,
                     "mentions_contrast": bool(hits), "contrast_done": bool(done)})
    d = pd.DataFrame(rows)
    d.to_csv(ROOT / "results/contrast_flags.csv", index=False)

    t = pd.crosstab(d.contrast_done, d.hemorrhage)
    a, b = int(t.loc[True, 1]) if True in t.index else 0, int(t.loc[True, 0]) if True in t.index else 0
    n1, n0 = int((d.hemorrhage == 1).sum()), int((d.hemorrhage == 0).sum())
    _, p = fisher_exact([[a, n1 - a], [b, n0 - b]])
    print(f"contrast done (report): bleeds {a}/{n1} ({100*a/n1:.1f}%), normals {b}/{n0} ({100*b/n0:.1f}%), Fisher p {p:.2g}")
    print("any contrast mention incl. recommendations: bleeds", int(d[d.hemorrhage == 1].mentions_contrast.sum()), "normals", int(d[d.hemorrhage == 0].mentions_contrast.sum()))
    print(pd.crosstab([d.maker, d.hemorrhage], d.contrast_done).to_string())
    print(pd.crosstab([d.split], [d.contrast_done, d.hemorrhage]).to_string())

    # Middle brain-level slab of up to 6 flagged studies, to check by eye.
    flagged = d[d.contrast_done].study_uid.head(6).tolist()
    if flagged:
        tiles = []
        for u in flagged:
            imgs = np.load(ROOT / "data/full_run/slabs" / f"{u}.npz")["images"]
            tiles.append(imgs[int(len(imgs) * 0.6)])
        Image.fromarray(np.hstack(tiles)).save(ROOT / "data/full_run/contrast_check.png")


if __name__ == "__main__":
    main()
