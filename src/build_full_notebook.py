"""Write notebooks/03_preprocess_all: convert every study to windowed slabs, on CPU, with no model.

All slabs are stored with a tissue measure, so the 48-slab cap and any empty-slab filter are applied
later, at the feature step, without repeating this long run. Labels are not used here.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / ".pydeps")]

import pandas as pd

errors = pd.read_csv(ROOT / "data/audit_raw/scan_errors.csv")
unread = sorted(set(errors.study_uid))

CODE = """# 03_preprocess_all: all studies to windowed 5 mm slabs. CPU only. Uses no labels and trains nothing.
import os, time, traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np, pandas as pd, torch, torch.nn.functional as F
try:
    import pydicom
except ImportError:
    os.system('pip install -q pydicom')
    import pydicom

FIRST = %s  # headers that failed before: these run first, so a problem shows early
THIN_MM, SLAB_MM = 2.5, 5.0
LOW, HIGH, SIZE = 0.0, 80.0, 224  # brain window: center 40 HU, width 80 HU
OUT = '/kaggle/working'
STOP_AFTER_S = 11 * 3600  # stop cleanly before the 12 hour limit
WORKERS = max(1, (os.cpu_count() or 2))
os.makedirs(f'{OUT}/slabs', exist_ok=True)
torch.set_num_threads(1)
t_start = time.time()
print('cpus', os.cpu_count(), 'cuda', torch.cuda.is_available(), 'input', os.listdir('/kaggle/input'), flush=True)

root = None
for base, dirs, _ in os.walk('/kaggle/input'):
    if '0_100_studies' in dirs:
        root = base
        break
assert root is not None, 'Dataset not attached: check the notebook Input panel'

# Slabs already saved by an earlier version, if that output is attached as an input.
done = set()
for base, _, files in os.walk('/kaggle/input'):
    if os.path.basename(base) == 'slabs':
        done |= {f[:-4] for f in files if f.endswith('.npz')}
print('already done', len(done), flush=True)

# Pool the series of every copy of every study.
rows = []
for batch in sorted(d for d in os.listdir(root) if d.endswith('_studies')):
    inner = os.path.join(root, batch, batch)
    for study in os.listdir(inner):
        p = os.path.join(inner, study)
        if study.startswith('1.2.') and os.path.isdir(p):
            for series in os.listdir(p):
                rows.append({'study_uid': study, 'batch': batch, 'series_uid': series, 'n_files': len(os.listdir(os.path.join(p, series))), 'path': os.path.join(p, series)})
series_table = pd.DataFrame(rows)
series_table.drop(columns='path').to_csv(f'{OUT}/all_series.csv', index=False)
# User rule: the series with the most slices. A tie goes to the copy outside 0_100.
ranked = series_table.assign(not_first=series_table.batch != '0_100_studies').sort_values(['n_files', 'not_first'])
chosen = ranked.drop_duplicates('study_uid', keep='last').set_index('study_uid')
print('studies', len(chosen), 'series rows', len(series_table), 'files in chosen series', int(chosen.n_files.sum()), flush=True)

def read_one(path):
    d = pydicom.dcmread(path, force=True)
    patched = False
    if 'TransferSyntaxUID' not in d.file_meta:
        d.file_meta.TransferSyntaxUID = pydicom.uid.ImplicitVRLittleEndian
    # Some files lack these image tags. Results are checked below through the brain HU value.
    if 'PixelData' in d:
        if 'PhotometricInterpretation' not in d:
            d.PhotometricInterpretation = 'MONOCHROME2'
            patched = True
        if 'SamplesPerPixel' not in d:
            d.SamplesPerPixel = 1
            patched = True
    return d, patched

def process(uid, path):
    t0 = time.time()
    row = {'study_uid': uid, 'path_batch': path.split('/')[-4] if path.count('/') > 4 else '', 'series_uid': os.path.basename(path)}
    try:
        zs, vols, thick, dropped, no_rescale, patched, orient, meta = [], [], [], 0, 0, 0, set(), {}
        for name in os.listdir(path):
            d, was_patched = read_one(os.path.join(path, name))
            patched += was_patched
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
            if not meta:
                meta = {f: str(d.get(f, '')) for f in ['Manufacturer', 'ManufacturerModelName', 'ConvolutionKernel', 'KVP', 'SliceThickness']}
            hu = d.pixel_array.astype(np.float32) * float(d.get('RescaleSlope', 1) or 1) + float(d.get('RescaleIntercept', 0) or 0)
            zs.append(float(np.dot(np.array(d.ImagePositionPatient, dtype=float), normal)))
            vols.append(hu)
            value = d.get('SliceThickness', None)
            thick.append(float(value) if value not in (None, '') else np.nan)
            orient.add(tuple(np.round(iop, 2)))
        shape = pd.Series([v.shape for v in vols]).mode()[0]
        keep = sorted((i for i, v in enumerate(vols) if v.shape == shape), key=lambda i: zs[i])
        dropped += len(vols) - len(keep)
        z, vol = np.array([zs[i] for i in keep]), np.stack([vols[i] for i in keep])
        spacing = float(np.median(np.diff(z))) if len(z) > 1 else np.nan
        # Thickness tag missing: use the measured spacing between slices instead.
        missing = bool(np.all(np.isnan(thick)))
        size = spacing if missing else float(np.nanmedian(thick))
        if size < THIN_MM:
            bins = np.floor((z - z.min()) / SLAB_MM).astype(int)
            ids = np.unique(bins)
            slabs = np.stack([vol[bins == b].mean(axis=0) for b in ids])
            slab_z = np.array([z[bins == b].mean() for b in ids])
        else:
            slabs, slab_z = vol, z
        # Share of pixels in the brain window: used later to find slabs with no head tissue.
        tissue = ((slabs >= LOW) & (slabs <= HIGH)).mean(axis=(1, 2))
        x = torch.from_numpy(np.clip((slabs - LOW) / (HIGH - LOW), 0, 1)).unsqueeze(1)
        images = F.interpolate(x, size=(SIZE, SIZE), mode='bilinear', align_corners=False, antialias=True).squeeze(1).numpy()
        np.savez_compressed(f'{OUT}/slabs/{uid}.npz', images=(images * 255).round().astype(np.uint8), z=slab_z, tissue=tissue)
        mid = slabs[len(slabs) // 2, 206:306, 206:306]
        row.update(meta, slices_read=len(z), dropped=dropped, no_rescale=no_rescale, patched=patched, orientations=len(orient), thickness_used=size, thickness_missing=missing,
                   spacing=spacing, z_span_mm=float(z.max() - z.min()), n_slabs=len(slabs), center_hu_median=float(np.median(mid)), npz_mb=os.path.getsize(f'{OUT}/slabs/{uid}.npz') / 2**20)
    except Exception:
        row['error'] = traceback.format_exc()[-500:]
    row['seconds'] = time.time() - t0
    return row

order = [u for u in FIRST if u in chosen.index] + sorted(set(chosen.index) - set(FIRST))
todo = [u for u in order if u not in done]
print('to process', len(todo), 'workers', WORKERS, flush=True)

def save(rows):
    pd.DataFrame(rows).to_csv(f'{OUT}/preprocess_log.csv', index=False)

results, stopped = [], False
# Submit in small groups, so the first studies finish first and the run can stop cleanly.
with ProcessPoolExecutor(WORKERS) as pool:
    for start in range(0, len(todo), WORKERS * 4):
        if time.time() - t_start > STOP_AFTER_S:
            stopped = True
            break
        group = todo[start:start + WORKERS * 4]
        for job in as_completed([pool.submit(process, u, chosen.loc[u, 'path']) for u in group]):
            r = job.result()
            results.append(r)
            if 'error' in r or r.get('patched') or r.get('thickness_missing'):
                print(r['study_uid'][-8:], {k: (round(v, 1) if isinstance(v, float) else v) for k, v in r.items() if k in ('slices_read', 'patched', 'thickness_used', 'n_slabs', 'center_hu_median', 'error')}, flush=True)
        save(results)
        print('finished', len(results), 'of', len(todo), 'elapsed', round(time.time() - t_start), 's', flush=True)

log = pd.DataFrame(results)
errors = log[log.error.notna()] if 'error' in log else log.iloc[0:0]
print('ok', len(log) - len(errors), 'errors', len(errors), 'stopped early', stopped)
print('remaining', len(todo) - len(results))
print('DONE seconds', round(time.time() - t_start))
""" % json.dumps(unread)

nb = {"metadata": {"kernelspec": {"language": "python", "display_name": "Python 3", "name": "python3"}, "language_info": {"name": "python"}},
      "nbformat_minor": 4, "nbformat": 4,
      "cells": [{"cell_type": "code", "metadata": {"trusted": True}, "outputs": [], "execution_count": None, "source": CODE}]}
(ROOT / "notebooks/03_preprocess_all.ipynb").write_text(json.dumps(nb, ensure_ascii=False), encoding="utf-8")
(ROOT / "notebooks/03_preprocess_all.py").write_text(CODE, encoding="utf-8", newline="\n")
compile(CODE, "03_preprocess_all", "exec")
print("written, syntax ok, first-run studies:", len(unread))
