"""Slab counts, empty slabs and neck extent, by label and by scanner maker.

Neck extent: a slab counts as brain if the area enclosed by bone (skull), minus the bone itself, is
large. Slabs below the lowest brain slab are counted as neck. This is an image-based approximation.
The empty-slab threshold is taken from Toshiba train tissue values only, without labels.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / ".pydeps")]

import numpy as np
import pandas as pd
from PIL import Image
from scipy import ndimage

SLABS = ROOT / "data/full_run/slabs"
RESULTS = ROOT / "results"
BRAIN_AREA_PX = 1500  # enclosed area in a 224x224 image; about 15-20 cm2 at a typical field of view


def brain_area(img):
    """Area inside the skull ring, excluding the bone itself."""
    bone = img >= 250
    filled = ndimage.binary_fill_holes(bone)
    return int((filled & ~bone).sum())


def main():
    splits = pd.read_csv(ROOT / "data/splits.csv")
    rows, train_tissue = [], []
    for r in splits.itertuples():
        a = np.load(SLABS / f"{r.study_uid}.npz")
        imgs, z, tissue = a["images"], a["z"], a["tissue"]
        area = np.array([brain_area(im) for im in imgs])
        brain = np.flatnonzero(area >= BRAIN_AREA_PX)
        low = brain.min() if len(brain) else 0
        high = brain.max() if len(brain) else len(z) - 1
        rows.append({"study_uid": r.study_uid, "hemorrhage": r.hemorrhage, "split": r.split, "maker": r.maker,
                     "n_slabs": len(z), "brain_slabs": len(brain), "neck_slabs": int(low),
                     "neck_mm": float(z[low] - z[0]), "above_brain_slabs": int(len(z) - 1 - high),
                     "z_span_mm": float(z[-1] - z[0])})
        if r.split == "train":
            train_tissue.append(tissue)
    d = pd.DataFrame(rows)
    d.to_csv(RESULTS / "slab_neck_per_study.csv", index=False)

    t = np.concatenate(train_tissue)
    q = np.percentile(t, [1, 2, 5, 10, 25, 50])
    print("train tissue fraction percentiles 1/2/5/10/25/50:", np.round(q, 4))
    print("train slabs with tissue < 0.01, 0.02, 0.05:", [round(float((t < v).mean()) * 100, 1) for v in (0.01, 0.02, 0.05)], "%")

    lab = d.assign(label=d.hemorrhage.map({0: "normal", 1: "bleed"}))
    cols = ["n_slabs", "brain_slabs", "neck_slabs", "neck_mm", "above_brain_slabs"]
    by_label = lab.groupby("label")[cols].median().round(1).assign(studies=lab.groupby("label").size())
    by_maker = lab.groupby(["maker", "label"])[cols].median().round(1).assign(studies=lab.groupby(["maker", "label"]).size())
    by_label.to_csv(RESULTS / "slab_neck_by_label.csv")
    by_maker.to_csv(RESULTS / "slab_neck_by_maker_label.csv")
    print("\nmedians by label\n", by_label.to_string())
    print("\nmedians by maker and label\n", by_maker.to_string())
    print("\nstudies over 48 slabs:", int((d.n_slabs > 48).sum()), "| no brain slab found:", int((d.brain_slabs == 0).sum()))

    # Contact sheet of one study, marking slabs judged as brain, to check the detector by eye.
    pick = d.sort_values("neck_mm").iloc[-1].study_uid
    a = np.load(SLABS / f"{pick}.npz")["images"]
    idx = np.linspace(0, len(a) - 1, 16).round().astype(int)
    tiles = []
    for i in idx:
        im = np.stack([a[i]] * 3, -1).copy()
        if brain_area(a[i]) >= BRAIN_AREA_PX:
            im[:6, :, :] = [0, 200, 0]  # green bar = counted as brain
        else:
            im[:6, :, :] = [220, 0, 0]  # red bar = counted as neck or empty
        tiles.append(im)
    sheet = np.vstack([np.hstack(tiles[i:i + 8]) for i in (0, 8)])
    Image.fromarray(sheet.astype(np.uint8)).save(ROOT / "data/full_run/neck_check.png")
    print("check image for study", pick[-8:])


if __name__ == "__main__":
    main()
