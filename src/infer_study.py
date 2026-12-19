"""Score ONE study for the demo report card. Research prototype, adds no new results.

Nothing is re-implemented here. The recipe is imported from the existing scripts:
  train_head.select_slabs / TopKHead  -> which slabs are kept, and the top-k study score
  metrics.apply_platt                 -> calibrated probability
  simulate_h3.cutoffs / tiers         -> tier cutoffs (derived from validation) and the tier rule
Demo mode reads cached features of VALIDATION studies only. The sealed sets are refused.
Live mode (DICOM folder -> ResNet50 on CPU) is in src/infer_dicom.py and reuses score_features() below.
"""
import json
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import numpy as np
import pandas as pd
import torch
import yaml

from metrics import apply_platt
from simulate_h3 import cutoffs, tiers
from train_head import TopKHead, select_slabs

CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
D = CFG["demo"]
OUT = ROOT / "outputs"
TIER_NAMES = {2: "Urgent", 1: "Uncertain", 0: "Routine"}  # codes used by simulate_h3.tiers

torch.manual_seed(CFG["seed"])  # nothing random happens below; fixed anyway


@lru_cache(maxsize=1)
def load_recipe():
    """Saved recipe, Platt numbers, cutoffs and the 3 heads. Read once."""
    recipe = json.loads((OUT / "recipe.json").read_text())
    platt = json.loads((OUT / "platt.json").read_text())
    heads = []
    for seed in recipe["seeds"]:
        # weights_only=False because our own file also stores the train mean/std as numpy arrays.
        ck = torch.load(OUT / f"head_seed{seed}.pt", map_location="cpu", weights_only=False)
        model = TopKHead(len(ck["mean"]), ck["k"])
        model.load_state_dict(ck["state"])
        model.eval()
        heads.append((model, ck["mean"], ck["std"]))
    t_low, t_high = cutoffs()  # same function as the H3 analysis; never typed in by hand
    return recipe, (platt["scale"], platt["bias"]), heads, t_low, t_high


def tier_of(p):
    """Tier name for one probability, using the existing rule and cutoffs."""
    _, _, _, t_low, t_high = load_recipe()
    return TIER_NAMES[int(tiers(np.array([p]), t_low, t_high)[0])]


def score_features(features, z, tissue):
    """Cached slab features of one study -> score, probability, tier, top slabs."""
    recipe, platt, heads, t_low, t_high = load_recipe()
    keep = select_slabs(tissue, recipe["threshold"], recipe["max_slabs"])
    bag = features[keep].astype(np.float32)
    seed_logits, slab_scores = [], []
    with torch.no_grad():
        for model, mean, std in heads:
            x = torch.from_numpy((bag - mean) / std)
            slab_scores.append(model.linear(x).squeeze(1).numpy())  # one score per slab
            seed_logits.append(float(model([x])[0]))                # mean of the top-k slab scores
    score = float(np.mean(seed_logits))            # seeds combined by averaging logits
    p = float(apply_platt(score, platt))
    slab_mean = np.mean(slab_scores, axis=0)       # slab score shown on the card = mean over the 3 seeds
    order = np.argsort(-slab_mean)[:D["top_slabs"]]
    n_nonempty = int((tissue >= recipe["threshold"]).sum())
    return {
        "score": score,
        "seed_logits": seed_logits,
        "probability": p,
        "tier": tier_of(p),
        "t_low": t_low,
        "t_high": t_high,
        "k": recipe["k"],
        "top_slabs": [{"slab_index": int(keep[i]), "z_mm": float(z[keep[i]]), "slab_score": float(slab_mean[i])} for i in order],
        # Every scored slab with its slab score (mean over the 3 heads), for the profile chart on the card.
        "slab_profile": [{"slab_index": int(keep[i]), "z_mm": float(z[keep[i]]), "slab_score": float(slab_mean[i])} for i in range(len(keep))],
        "n_slabs_used": int(len(keep)),
        "n_slabs_total": int(len(tissue)),
        "n_empty_dropped": int(len(tissue) - n_nonempty) if n_nonempty else 0,
        "capped": n_nonempty > recipe["max_slabs"],
    }


@lru_cache(maxsize=1)
def validation_ids():
    splits = pd.read_csv(ROOT / CFG["paths"]["splits"])
    return tuple(splits.loc[splits.split == D["allowed_split"], "study_uid"])


@lru_cache(maxsize=1)
def thickness_table():
    return pd.read_csv(ROOT / D["preprocess_log"], usecols=["study_uid", "thickness_used"]).set_index("study_uid").thickness_used


def score_demo_study(study_uid):
    """Demo mode: one VALIDATION study from its cached features."""
    if study_uid not in validation_ids():
        raise ValueError("Demo mode only scores validation studies. The sealed sets are never read here.")
    f = np.load(ROOT / D["features"] / f"{study_uid}.npz")
    card = score_features(f["features"], f["z"], f["tissue"])
    card["study_uid"] = study_uid
    # Thin series were averaged into about 5 mm slabs during preprocessing; say so on the card.
    card["thickness_mm"] = float(thickness_table()[study_uid])
    card["thin"] = card["thickness_mm"] < CFG["preprocess"]["average_below_mm"]
    card["warnings"] = warnings_for(card)
    return card


def warnings_for(card):
    """Fixed warning sentences. No generated text."""
    P = CFG["preprocess"]
    w = []
    if card.get("thin"):
        w.append(f"Thin series ({card['thickness_mm']:g} mm): slices were averaged into about {P['target_slab_mm']:g} mm slabs.")
    if card["capped"]:
        w.append(f"More than {P['max_slabs']} slabs: reduced to {P['max_slabs']} evenly spaced slabs.")
    if card["n_empty_dropped"]:
        w.append(f"{card['n_empty_dropped']} nearly empty slab(s) dropped before scoring.")
    # Short series: fewer slabs than the k the study score averages over (k from outputs/recipe.json).
    if card["n_slabs_used"] < card["k"]:
        w.append(f"Short series: only {card['n_slabs_used']} slab(s) after preprocessing, fewer than the {card['k']} the score averages.")
        w.append("Very few slices: the score is not reliable")
    return w


def saved_validation_scores():
    """Saved value per validation study: mean of the 3 saved seed logits, then the saved Platt numbers."""
    recipe, platt, _, _, _ = load_recipe()
    frames = [pd.read_csv(OUT / f"logits_val_seed{s}.csv").set_index("study_uid") for s in recipe["seeds"]]
    d = frames[0][["hemorrhage"]].copy()
    d["saved_score"] = sum(f.logit for f in frames) / len(frames)
    d["saved_probability"] = apply_platt(d.saved_score.to_numpy(), platt)
    return d


def match_table(study_uids=None):
    """App value vs saved value for validation studies. Nothing is adjusted to make them agree."""
    saved = saved_validation_scores()
    rows = []
    for uid in (saved.index if study_uids is None else study_uids):
        c = score_demo_study(uid)
        rows.append({"study_uid": uid, "app_score": c["score"], "saved_score": saved.saved_score[uid],
                     "app_probability": c["probability"], "saved_probability": saved.saved_probability[uid], "tier": c["tier"]})
    t = pd.DataFrame(rows)
    t["score_diff"] = (t.app_score - t.saved_score).abs()
    t["probability_diff"] = (t.app_probability - t.saved_probability).abs()
    t["match"] = (t.score_diff <= D["match_tolerance"]) & (t.probability_diff <= D["match_tolerance"])
    return t


def pick_demo_studies():
    """Fixed rule: in each (tier, label) group from config, the validation study with the median probability."""
    saved = saved_validation_scores()
    saved["tier"] = [tier_of(p) for p in saved.saved_probability]
    picks = []
    for tier, label in D["pick_groups"]:
        g = saved[(saved.tier == tier) & (saved.hemorrhage == label)].sort_values("saved_probability")
        picks.append(g.index[(len(g) - 1) // 2])
    return picks


if __name__ == "__main__":
    # Match check on every validation study, then the demo studies (saved for the poster-number rows).
    full = match_table()
    print(f"validation studies: {len(full)}, all match within {D['match_tolerance']}: {bool(full.match.all())}, "
          f"largest score diff {full.score_diff.max():.2e}, largest probability diff {full.probability_diff.max():.2e}")
    demo = match_table(pick_demo_studies())
    demo.to_csv(ROOT / CFG["paths"]["results"] / "demo_match_check.csv", index=False)
    pd.set_option("display.width", 250)
    print(demo.assign(study_uid="..." + demo.study_uid.str[-8:]).to_string(index=False, float_format=lambda v: f"{v:.6f}"))
