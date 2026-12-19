"""Live mode: score ONE study from a DICOM folder on this laptop. Research prototype, adds no results.

Nothing is re-implemented. The preprocessing and feature code is LOADED from the Kaggle notebooks:
  notebooks/03_preprocess_all.py -> read_one(), process()  (HU, 5 mm slabs, brain window 40/80, 224x224, tissue)
  notebooks/04_features.py       -> MEAN, STD, features()  (frozen ImageNet ResNet50, 2048 numbers per slab)
Those notebooks are Kaggle scripts that start scanning /kaggle/input when run, so they cannot be imported.
Instead this file reads their source and runs only the named functions and constants, unchanged.
Then infer_study.score_features() applies the 3 heads, top-k, Platt scaling and the tier rule, as in demo mode.

Studies from the two sealed sets are refused from the file header, before any pixel is read.
No DICOM file is copied or stored: slabs go to a temporary folder that is deleted at the end.
Run:  python src/infer_dicom.py <folder>            score one study
      python src/infer_dicom.py --check <folder>    compare validation studies in <folder> with the cached results
"""
import ast
import hashlib
import os
import sys
import tempfile
import time
import traceback
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]
sys.path.append(str(ROOT / ".pydeps_app"))  # pydicom lives here

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F

import infer_study as inf
import scanner_info

CFG, D = inf.CFG, inf.D
L = D["live"]
P = CFG["preprocess"]

torch.manual_seed(CFG["seed"])  # nothing random happens below; fixed anyway

# The Moscow UIDs have parts with leading zeros, which the DICOM standard does not allow.
# pydicom reads them fine but warns for every file; hide only that one warning.
import warnings
warnings.filterwarnings("ignore", message="Invalid value for VR UI")


class SealedStudyError(ValueError):
    """Raised when a study belongs to a sealed test set."""


def load_from_notebook(rel_path, functions, constants, namespace):
    """Run only the named functions and constant lines of a notebook script, unchanged, inside `namespace`."""
    tree = ast.parse((ROOT / rel_path).read_text(encoding="utf-8"))
    keep = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in functions:
            keep.append(node)
        elif isinstance(node, ast.Assign):
            names = {n.id for t in node.targets for n in ast.walk(t) if isinstance(n, ast.Name)}
            if names and names <= set(constants):
                keep.append(node)
    found = {n.name for n in keep if isinstance(n, ast.FunctionDef)}
    if found != set(functions):
        raise SystemExit(f"STOP: {rel_path} no longer defines {sorted(set(functions) - found)}")
    exec(compile(ast.Module(body=keep, type_ignores=[]), str(ROOT / rel_path), "exec"), namespace)
    return namespace


@lru_cache(maxsize=1)
def preprocess_code():
    """read_one() and process() from the preprocessing notebook, with its own constants."""
    import pydicom
    ns = {"os": os, "time": time, "traceback": traceback, "np": np, "pd": pd, "torch": torch, "F": F, "pydicom": pydicom}
    load_from_notebook(L["preprocess_source"], ["read_one", "process"], ["THIN_MM", "SLAB_MM", "LOW", "HIGH", "SIZE"], ns)
    # The notebook's numbers must be the ones written in config.yaml. Stop if they ever disagree.
    expected = (P["average_below_mm"], P["target_slab_mm"], P["window_center_hu"] - P["window_width_hu"] / 2,
                P["window_center_hu"] + P["window_width_hu"] / 2, P["image_size"])
    if (ns["THIN_MM"], ns["SLAB_MM"], ns["LOW"], ns["HIGH"], ns["SIZE"]) != expected:
        raise SystemExit("STOP: preprocessing constants in the notebook and in config.yaml disagree")
    return ns


@lru_cache(maxsize=1)
def feature_code():
    """features() from the feature notebook, with the same ResNet50 weights, read from a local file only."""
    from torchvision.models import resnet50
    path = Path(os.path.expanduser(L["weights_file"]))
    if not path.exists():
        raise FileNotFoundError(f"ResNet50 weights not found at {path}. Live mode needs this file; see README.")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if not digest.startswith(L["weights_sha256_prefix"]):
        raise RuntimeError(f"ResNet50 weights file is damaged or not {L['weights_name']} (hash starts {digest[:8]}).")
    model = resnet50(weights=None)  # weights=None: never downloads
    model.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))
    model.fc = torch.nn.Identity()  # as in 04_features.py: keep the 2048 features
    model = model.eval()
    ns = {"torch": torch, "model": model, "device": "cpu"}
    load_from_notebook(L["features_source"], ["features"], ["MEAN", "STD"], ns)
    return ns


def find_series(folder):
    """Series rule: the folder (this one or one inside it) holding the most files = the series with the most slices."""
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(f"Not a folder on this computer: {folder}")
    counts = {}
    for base, _, files in os.walk(folder):
        if files:
            counts[base] = len(files)
    if not counts:
        raise FileNotFoundError(f"No files found in {folder}")
    best = max(sorted(counts), key=lambda b: counts[b])
    return best, counts[best], len(counts)


def study_uid_of(series_dir):
    """StudyInstanceUID from the first readable header in the series (no pixels are decoded here)."""
    read_one = preprocess_code()["read_one"]
    for name in sorted(os.listdir(series_dir)):
        try:
            d, _ = read_one(os.path.join(series_dir, name))
        except Exception:
            continue
        uid = str(d.get("StudyInstanceUID", "")).strip()
        if uid:
            return uid
    raise ValueError("No StudyInstanceUID found in this folder. Is it a DICOM series?")


@lru_cache(maxsize=1)
def split_table():
    s = pd.read_csv(ROOT / CFG["paths"]["splits"], usecols=["study_uid", "split"])
    return dict(zip(s.study_uid, s.split))


def origin_of(study_uid):
    """Where a study sits in data/splits.csv -> (origin, fixed note). Sealed sets are refused."""
    split = split_table().get(study_uid, "outside")
    if split in L["refused_splits"]:
        raise SealedStudyError(L["refusal"])
    return split, L["origin_notes"][split]


def score_dicom_folder(folder, return_arrays=False):
    """DICOM folder -> report card dict (same fields as demo mode, plus origin note and timings)."""
    t0 = time.time()
    series_dir, n_files, n_series = find_series(folder)
    uid = study_uid_of(series_dir)
    origin, note = origin_of(uid)  # refuses sealed studies here, before any pixel is read
    pre = preprocess_code()
    with tempfile.TemporaryDirectory() as tmp:  # slabs are written here by process() and deleted afterwards
        os.makedirs(os.path.join(tmp, "slabs"))
        pre["OUT"] = tmp
        row = pre["process"](uid, series_dir.replace("\\", "/"))
        if "error" in row:
            raise RuntimeError("Preprocessing failed:\n" + row["error"])
        with np.load(os.path.join(tmp, "slabs", f"{uid}.npz")) as a:
            images, z, tissue = a["images"], a["z"], a["tissue"]
    t1 = time.time()
    # Same storage step as 04_features.py: features are kept as 16-bit floats.
    feats = feature_code()["features"](images).astype(np.float16)
    t2 = time.time()
    card = inf.score_features(feats, z, tissue)
    card.update(study_uid=uid, origin=origin, origin_note=note, mode_note=L["note"],
                thickness_mm=float(row["thickness_used"]), thin=float(row["thickness_used"]) < P["average_below_mm"],
                n_files=n_files, n_series=n_series, slices_read=int(row["slices_read"]),
                seconds={"dicom_to_slabs": t1 - t0, "resnet50": t2 - t1, "heads": time.time() - t2, "total": time.time() - t0})
    card["scanner"] = scanner_info.read_series(series_dir)  # header only, shown on the card; not used by the model
    card["warnings"] = inf.warnings_for(card)
    if return_arrays:
        card["arrays"] = {"images": images, "features": feats, "z": z, "tissue": tissue}
    return card


def check(folder):
    """Live result vs cached result for every VALIDATION study found in `folder`. Nothing is adjusted to match."""
    saved = inf.saved_validation_scores()
    rows = []
    for study in sorted(p for p in Path(folder).iterdir() if p.is_dir()):
        c = score_dicom_folder(study, return_arrays=True)
        uid = c["study_uid"]
        if c["origin"] != D["allowed_split"]:
            print("skipped (not validation):", uid[-8:])
            continue
        # Where does any difference come from? Compare each stage with its cached file.
        slab = np.load(ROOT / "data/full_run/slabs" / f"{uid}.npz")
        feat = np.load(ROOT / D["features"] / f"{uid}.npz")
        same_shape = slab["images"].shape == c["arrays"]["images"].shape
        rows.append({
            "study": "..." + uid[-8:], "live_score": c["score"], "cached_score": saved.saved_score[uid],
            "live_p": c["probability"], "cached_p": saved.saved_probability[uid],
            "live_tier": c["tier"], "cached_tier": inf.tier_of(saved.saved_probability[uid]),
            "slabs": len(c["arrays"]["z"]),
            "image_max_diff": int(np.abs(slab["images"].astype(int) - c["arrays"]["images"].astype(int)).max()) if same_shape else -1,
            "feature_max_diff": float(np.abs(feat["features"].astype(np.float32) - c["arrays"]["features"].astype(np.float32)).max()) if same_shape else -1.0,
            "seconds_slabs": c["seconds"]["dicom_to_slabs"], "seconds_resnet": c["seconds"]["resnet50"], "seconds_total": c["seconds"]["total"],
        })
    t = pd.DataFrame(rows)
    t["score_diff"] = (t.live_score - t.cached_score).abs()
    t["p_diff"] = (t.live_p - t.cached_p).abs()
    t["match"] = (t.score_diff <= D["match_tolerance"]) & (t.p_diff <= D["match_tolerance"])
    return t


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    if len(sys.argv) == 3 and sys.argv[1] == "--check":
        table = check(sys.argv[2])
        table.to_csv(ROOT / CFG["paths"]["results"] / "live_match_check.csv", index=False)
        print(table.to_string(index=False, float_format=lambda v: f"{v:.6f}"))
    elif len(sys.argv) == 2:
        card = score_dicom_folder(sys.argv[1])
        for key in ("study_uid", "origin", "origin_note", "score", "probability", "tier", "n_slabs_used", "warnings", "seconds"):
            print(f"{key}: {card[key]}")
    else:
        print(__doc__)
