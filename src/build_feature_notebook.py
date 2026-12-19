"""Write notebooks/04_features: frozen ImageNet ResNet50 features for every saved slab.

Features are computed for all slabs, so the empty-slab threshold and the 48-slab cap can be applied
later, during head training, without repeating this step. Uses no labels and trains nothing.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CODE = """# 04_features: frozen ResNet50 features for every slab. Uses no labels and trains nothing.
import os, time
import numpy as np, pandas as pd, torch
from torchvision.models import resnet50, ResNet50_Weights

OUT = '/kaggle/working'
os.makedirs(f'{OUT}/features', exist_ok=True)
device = 'cuda' if torch.cuda.is_available() else 'cpu'
t0 = time.time()

# Find the slabs folder from the attached 03_preprocess_all output, wherever Kaggle mounts it.
slab_dirs = [base for base, _, files in os.walk('/kaggle/input') if os.path.basename(base) == 'slabs' and any(f.endswith('.npz') for f in files)]
print('device', device, 'slab folders', slab_dirs, flush=True)
assert slab_dirs, 'No slabs found: attach the 7etah output (version with the full run) as Input'
files = {}
for d in slab_dirs:
    for f in os.listdir(d):
        if f.endswith('.npz'):
            files.setdefault(f[:-4], os.path.join(d, f))
print('studies with slabs', len(files), flush=True)

model = resnet50(weights=ResNet50_Weights.IMAGENET1K_V2)
model.fc = torch.nn.Identity()
model = model.to(device).eval()
MEAN = torch.tensor([0.485, 0.456, 0.406], device=device).view(1, 3, 1, 1)
STD = torch.tensor([0.229, 0.224, 0.225], device=device).view(1, 3, 1, 1)

@torch.no_grad()
def features(images, batch=64):
    out = []
    for i in range(0, len(images), batch):
        x = torch.from_numpy(images[i:i + batch]).float().div(255).to(device).unsqueeze(1).repeat(1, 3, 1, 1)
        with torch.autocast(device, enabled=device == 'cuda'):
            out.append(model((x - MEAN) / STD).float().cpu())
    return torch.cat(out).numpy()

rows = []
for i, (uid, path) in enumerate(sorted(files.items())):
    a = np.load(path)
    f = features(a['images'])
    np.savez_compressed(f'{OUT}/features/{uid}.npz', features=f.astype(np.float16), z=a['z'], tissue=a['tissue'])
    rows.append({'study_uid': uid, 'n_slabs': len(f), 'feature_dim': f.shape[1], 'finite': bool(np.isfinite(f).all())})
    if i % 100 == 0:
        print('done', i, 'of', len(files), round(time.time() - t0), 's', flush=True)
log = pd.DataFrame(rows)
log.to_csv(f'{OUT}/features_log.csv', index=False)
print('studies', len(log), 'slabs', int(log.n_slabs.sum()), 'all finite', bool(log.finite.all()))
print('DONE seconds', round(time.time() - t0))
"""

nb = {"metadata": {"kernelspec": {"language": "python", "display_name": "Python 3", "name": "python3"}, "language_info": {"name": "python"}},
      "nbformat_minor": 4, "nbformat": 4,
      "cells": [{"cell_type": "code", "metadata": {"trusted": True}, "outputs": [], "execution_count": None, "source": CODE}]}
(ROOT / "notebooks/04_features.ipynb").write_text(json.dumps(nb, ensure_ascii=False), encoding="utf-8")
(ROOT / "notebooks/04_features.py").write_text(CODE, encoding="utf-8", newline="\n")
compile(CODE, "04_features", "exec")
print("written, syntax ok")
