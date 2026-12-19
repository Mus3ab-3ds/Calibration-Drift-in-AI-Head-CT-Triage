"""Write notebooks/02_preprocess_test.ipynb: a 20-study run from the train split only.

Measures slab counts, time and disk use, and rereads the headers that could not be read before.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / ".pydeps")]

import numpy as np
import pandas as pd

splits = pd.read_csv(ROOT / "data/splits.csv")
hdr = pd.read_csv(ROOT / "data/audit_raw/series_headers.csv", low_memory=False)
errors = pd.read_csv(ROOT / "data/audit_raw/scan_errors.csv")
files = hdr.groupby("study_uid").n_files.max()
train = splits[splits.split == "train"].assign(n=lambda d: d.study_uid.map(files)).sort_values(["n", "study_uid"])
picked = []
for label, g in train.groupby("hemorrhage"):
    # Ten per label, spread evenly from the fewest to the most slices.
    idx = np.linspace(0, len(g) - 1, 10).round().astype(int)
    picked += [[u, int(label)] for u in g.iloc[idx].study_uid]
unread = sorted(set(errors.study_uid))

CODE = """# 02_preprocess_test: 20 train studies only. Measures slabs, time and size. Trains nothing.
import os, time, traceback
import numpy as np, pandas as pd, torch, torch.nn.functional as F
try:
    import pydicom
except ImportError:
    os.system('pip install -q pydicom')
    import pydicom
from torchvision.models import resnet50, ResNet50_Weights

STUDIES = %s
UNREAD = %s
THIN_MM, SLAB_MM, MAX_SLABS = 2.5, 5.0, 48
LOW, HIGH, SIZE = 0.0, 80.0, 224  # brain window: center 40 HU, width 80 HU
OUT = '/kaggle/working'
os.makedirs(f'{OUT}/slabs', exist_ok=True)
device = 'cuda' if torch.cuda.is_available() else 'cpu'
print('device', device, 'input', os.listdir('/kaggle/input'))

root = None
for base, dirs, _ in os.walk('/kaggle/input'):
    if '0_100_studies' in dirs:
        root = base
        break
assert root is not None, 'Dataset not attached: check the notebook Input panel'

# Every copy of every study. The copy outside 0_100 comes last and is the one used.
copies = {}
for batch in sorted(d for d in os.listdir(root) if d.endswith('_studies')):
    inner = os.path.join(root, batch, batch)
    for name in os.listdir(inner):
        p = os.path.join(inner, name)
        if name.startswith('1.2.') and os.path.isdir(p):
            copies.setdefault(name, []).append((batch, p))

def listing(path):
    return {s: len(os.listdir(os.path.join(path, s))) for s in os.listdir(path)}

# Do repeated studies hold the same series and slice counts?
rows = []
for uid, c in copies.items():
    if len(c) > 1:
        a, b = listing(c[0][1]), listing(c[-1][1])
        rows.append({'study_uid': uid, 'batches': c[0][0] + ' + ' + c[-1][0], 'identical': a == b,
                     'series_first': len(a), 'series_last': len(b), 'files_first': sum(a.values()), 'files_last': sum(b.values())})
dups = pd.DataFrame(rows)
dups.to_csv(f'{OUT}/repeat_check.csv', index=False)
print('repeats', len(dups), 'identical listing', int(dups.identical.sum()))

def read_one(path):
    d = pydicom.dcmread(path, force=True)
    if 'TransferSyntaxUID' not in d.file_meta:
        d.file_meta.TransferSyntaxUID = pydicom.uid.ImplicitVRLittleEndian
    return d

# Reread the series whose first file failed before, now with force=True.
rows = []
for uid in UNREAD:
    path = copies[uid][-1][1]
    for series in os.listdir(path):
        ser = os.path.join(path, series)
        name = sorted(os.listdir(ser))[0]
        row = {'study_uid': uid, 'series_uid': series, 'n_files': len(os.listdir(ser)), 'first_file': name, 'first_bytes': os.path.getsize(os.path.join(ser, name))}
        try:
            d = read_one(os.path.join(ser, name))
            for f in ['Manufacturer', 'ManufacturerModelName', 'ConvolutionKernel', 'SliceThickness', 'KVP', 'Rows', 'Columns', 'RescaleSlope', 'RescaleIntercept', 'ImageOrientationPatient']:
                row[f] = str(d.get(f, None))
            row['has_pixels'] = 'PixelData' in d
        except Exception as e:
            row['error'] = repr(e)[:200]
        rows.append(row)
pd.DataFrame(rows).to_csv(f'{OUT}/reread_headers.csv', index=False)
print('reread series', len(rows), 'with pixels', sum(bool(r.get('has_pixels')) for r in rows))

def choose_series(path):
    # User rule: the series with the most slices.
    return max(os.listdir(path), key=lambda s: len(os.listdir(os.path.join(path, s))))

def read_series(path):
    # Convert to Hounsfield units and sort by position along the slice normal.
    zs, vols, thick, dropped, no_rescale, orient = [], [], [], 0, 0, set()
    for name in os.listdir(path):
        d = read_one(os.path.join(path, name))
        kind = str(d.get('ImageType', '')).upper()
        if 'PixelData' not in d or 'LOCALIZER' in kind or 'ImagePositionPatient' not in d or 'ImageOrientationPatient' not in d:
            dropped += 1
            continue
        iop = np.array(d.ImageOrientationPatient, dtype=float)
        normal = np.cross(iop[:3], iop[3:])
        if abs(normal[2]) < 0.7:  # not close to axial
            dropped += 1
            continue
        if 'RescaleSlope' not in d or 'RescaleIntercept' not in d:
            no_rescale += 1
        hu = d.pixel_array.astype(np.float32) * float(d.get('RescaleSlope', 1)) + float(d.get('RescaleIntercept', 0))
        zs.append(float(np.dot(np.array(d.ImagePositionPatient, dtype=float), normal)))
        vols.append(hu)
        thick.append(float(d.get('SliceThickness', np.nan)))
        orient.add(tuple(np.round(iop, 2)))
    shape = pd.Series([v.shape for v in vols]).mode()[0]
    keep = [i for i, v in enumerate(vols) if v.shape == shape]
    dropped += len(vols) - len(keep)
    order = sorted(keep, key=lambda i: zs[i])
    return np.array([zs[i] for i in order]), np.stack([vols[i] for i in order]), float(np.nanmedian(thick)), dropped, no_rescale, len(orient)

def make_slabs(z, vol, thick):
    # Thin series: average HU into 5 mm slabs along z. Thicker series keep their slices.
    if thick < THIN_MM:
        bins = np.floor((z - z.min()) / SLAB_MM).astype(int)
        ids = np.unique(bins)
        return np.stack([vol[bins == b].mean(axis=0) for b in ids]), np.array([z[bins == b].mean() for b in ids])
    return vol, z

def to_images(slabs):
    # Brain window after averaging, scaled to [0, 1], then resized.
    x = torch.from_numpy(np.clip((slabs - LOW) / (HIGH - LOW), 0, 1)).unsqueeze(1)
    return F.interpolate(x, size=(SIZE, SIZE), mode='bilinear', align_corners=False, antialias=True).squeeze(1).numpy()

weights = ResNet50_Weights.IMAGENET1K_V2
model = resnet50(weights=weights)
model.fc = torch.nn.Identity()
model = model.to(device).eval()
MEAN = torch.tensor([0.485, 0.456, 0.406], device=device).view(1, 3, 1, 1)
STD = torch.tensor([0.229, 0.224, 0.225], device=device).view(1, 3, 1, 1)

@torch.no_grad()
def features(images, batch=64):
    out = []
    for i in range(0, len(images), batch):
        x = torch.from_numpy(images[i:i + batch]).float().to(device).unsqueeze(1).repeat(1, 3, 1, 1)
        with torch.autocast(device, enabled=device == 'cuda'):
            out.append(model((x - MEAN) / STD).float().cpu())
    return torch.cat(out).numpy()

rows = []
for uid, label in STUDIES:
    t0 = time.time()
    row = {'study_uid': uid, 'hemorrhage': label}
    try:
        path = copies[uid][-1][1]
        series = choose_series(path)
        z, vol, thick, dropped, no_rescale, n_orient = read_series(os.path.join(path, series))
        t1 = time.time()
        slabs, sz = make_slabs(z, vol, thick)
        n_before = len(slabs)
        if n_before > MAX_SLABS:
            idx = np.linspace(0, n_before - 1, MAX_SLABS).round().astype(int)
            slabs, sz = slabs[idx], sz[idx]
        images = to_images(slabs)
        stored = (images * 255).round().astype(np.uint8)
        file = f'{OUT}/slabs/{uid}.npz'
        np.savez_compressed(file, images=stored, z=sz)
        t2 = time.time()
        f = features(stored.astype(np.float32) / 255)
        t3 = time.time()
        center = slabs[len(slabs) // 2, 206:306, 206:306]
        row.update(series_uid=series, n_series=len(os.listdir(path)), slices_read=len(z), dropped=dropped, no_rescale=no_rescale, orientations=n_orient,
                   thickness=thick, spacing=float(np.median(np.diff(z))) if len(z) > 1 else None, z_span_mm=float(z.max() - z.min()),
                   slabs_before_cap=n_before, slabs_kept=len(slabs), capped=n_before > MAX_SLABS, npz_mb=os.path.getsize(file) / 2**20,
                   feature_shape=str(f.shape), center_hu_median=float(np.median(center)), hu_min=float(vol.min()), hu_max=float(vol.max()),
                   sec_read=t1 - t0, sec_slabs=t2 - t1, sec_features=t3 - t2, sec_total=t3 - t0)
    except Exception:
        row['error'] = traceback.format_exc()[-600:]
    rows.append(row)
    print(uid[-8:], label, {k: (round(v, 1) if isinstance(v, float) else v) for k, v in row.items() if k in ('slices_read', 'thickness', 'slabs_before_cap', 'slabs_kept', 'sec_total', 'error')}, flush=True)

r = pd.DataFrame(rows)
r.to_csv(f'{OUT}/preprocess_test.csv', index=False)
ok = r[r.error.isna()] if 'error' in r else r
print('ok', len(ok), 'of', len(r))
print(ok.groupby('hemorrhage')[['slices_read', 'slabs_before_cap', 'slabs_kept', 'z_span_mm', 'npz_mb', 'sec_total']].describe().T.round(1).to_string())
print('capped', int(ok.capped.sum()), 'dropped', int(ok.dropped.sum()), 'no rescale', int(ok.no_rescale.sum()))
print('mean seconds read', ok.sec_read.mean(), 'slabs', ok.sec_slabs.mean(), 'features', ok.sec_features.mean())
print('DONE')
""" % (json.dumps(picked), json.dumps(unread))

nb = {"metadata": {"kernelspec": {"language": "python", "display_name": "Python 3", "name": "python3"}, "language_info": {"name": "python"}},
      "nbformat_minor": 4, "nbformat": 4,
      "cells": [{"cell_type": "code", "metadata": {"trusted": True}, "outputs": [], "execution_count": None, "source": CODE}]}
out = ROOT / "notebooks/02_preprocess_test.ipynb"
out.write_text(json.dumps(nb, ensure_ascii=False), encoding="utf-8")
print("studies", len(picked), "unread", len(unread), "bytes", out.stat().st_size)
print(train[train.study_uid.isin([p[0] for p in picked])].groupby("hemorrhage").n.describe().round(0).to_string())
