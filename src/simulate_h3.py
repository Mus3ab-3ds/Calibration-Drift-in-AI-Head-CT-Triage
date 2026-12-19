"""H3 (exploratory): does recalibration on the shifted scanners recover triage benefit lost to the shift?

Tiered policy: Urgent, then Uncertain, then Routine, FIFO within each tier. Cutoffs are probabilities
fixed on validation (PREREGISTRATION.md). Real model scores are used, resampled within class so every
set runs at the same bleed rate. Same arrivals, read times and labels for all policies in a seed.
B = FIFO bleed P95 wait minus tiered bleed P95 wait (positive = benefit).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import numpy as np
import pandas as pd
import yaml

from metrics import apply_platt
from simulate_queue import bootstrap_ci, make_scenario, outcomes, simulate

CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
S = CFG["simulator"]
OUT, RESULTS = ROOT / "outputs", ROOT / "results"


def cutoffs():
    """Routine below t_low keeps 95% of validation bleeds above it; Urgent from 90% validation specificity."""
    platt = json.loads((OUT / "platt.json").read_text())
    seeds = json.loads((OUT / "recipe.json").read_text())["seeds"]
    frames = [pd.read_csv(OUT / f"logits_val_seed{s}.csv").set_index("study_uid") for s in seeds]
    logit = sum(f.logit for f in frames) / len(frames)
    y = frames[0].hemorrhage.to_numpy()
    p = apply_platt(logit.to_numpy(), (platt["scale"], platt["bias"]))
    t_low = float(np.quantile(p[y == 1], 0.05, method="lower"))
    t_high = float(np.quantile(p[y == 0], 0.90, method="higher"))
    if not t_low < t_high:
        raise SystemExit(f"STOP: cutoffs overlap (low {t_low:.3f}, high {t_high:.3f})")
    return t_low, t_high


def tiers(p, t_low, t_high):
    """2 = Urgent, 1 = Uncertain, 0 = Routine."""
    return np.where(p >= t_high, 2, np.where(p < t_low, 0, 1))


def score_sets():
    """Probabilities and labels for the three score sets of H3."""
    platt = json.loads((OUT / "platt.json").read_text())
    ab = (platt["scale"], platt["bias"])
    internal = pd.read_csv(OUT / "logits_internal.csv")
    shifted = pd.read_csv(OUT / "logits_shifted.csv")
    cross = np.load(OUT / "shifted_crossfit_p.npy")
    return {
        "B0 internal": (internal.hemorrhage.to_numpy(), apply_platt(internal.logit.to_numpy(), ab)),
        "B1 shifted raw": (shifted.hemorrhage.to_numpy(), apply_platt(shifted.logit.to_numpy(), ab)),
        "B2 shifted recalibrated": (shifted.hemorrhage.to_numpy(), cross),
    }


def run(rho, readers, prevalence, t_low, t_high, sets):
    """Per-seed benefits B0, B1, B2 at one setting. B1 and B2 use the same resampled shifted studies."""
    per_seed = []
    for seed in range(S["n_seeds"]):
        sc = make_scenario(seed, S["n_cases"], rho, readers, prevalence, S["read_time_median_min"], S["read_time_sigma"])
        lab = sc["labels"]
        fifo = outcomes(simulate(sc["arrivals"], sc["read"], readers), lab, S["burn_in"], S["target_time_min"])["bleed_p95"]
        rng = np.random.default_rng([seed, 7])
        row = {"seed": seed}
        picks = {}
        for name, (y, p) in sets.items():
            key = "shifted" if "shifted" in name else "internal"
            if key not in picks:  # resample studies within class, once per score source
                pos, neg = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
                picks[key] = np.where(lab, rng.choice(pos, len(lab)), rng.choice(neg, len(lab)))
            t = tiers(p[picks[key]], t_low, t_high)
            row[name] = fifo - outcomes(simulate(sc["arrivals"], sc["read"], readers, t.astype(float)), lab, S["burn_in"], S["target_time_min"])["bleed_p95"]
        per_seed.append(row)
    return pd.DataFrame(per_seed)


def summarise(d, setting):
    b0, b1, b2 = d["B0 internal"], d["B1 shifted raw"], d["B2 shifted recalibrated"]
    loss, gain = b0 - b1, b2 - b1
    ci = lambda x: bootstrap_ci(x, S["n_boot"], 0)
    lci, gci = ci(loss), ci(gain)
    r = gain.mean() / loss.mean() if loss.mean() != 0 else np.nan
    testable = lci[0] > 0
    return {**setting, "B0": b0.mean(), "B1": b1.mean(), "B2": b2.mean(),
            "L": loss.mean(), "L_ci_low": lci[0], "L_ci_high": lci[1],
            "B2_minus_B1": gain.mean(), "gain_ci_low": gci[0], "gain_ci_high": gci[1], "R": r,
            "testable": testable, "supported": bool(testable and r >= 0.5 and gci[0] > 0)}


def main():
    t_low, t_high = cutoffs()
    sets = score_sets()
    tier_rows = []
    for name, (y, p) in sets.items():
        t = tiers(p, t_low, t_high)
        for lvl, nm in ((2, "Urgent"), (1, "Uncertain"), (0, "Routine")):
            m = t == lvl
            tier_rows.append({"scores": name, "tier": nm, "studies": int(m.sum()), "bleeds": int(y[m].sum()),
                              "bleed_share_in_tier": round(float(y[m].mean()), 3) if m.any() else None})
    tiers_df = pd.DataFrame(tier_rows)
    tiers_df.to_csv(RESULTS / "h3_tier_counts.csv", index=False)

    main_set = {"utilization": S["main_utilization"], "readers": S["default_readers"], "prevalence": S["default_prevalence"]}
    seeds = run(main_set["utilization"], main_set["readers"], main_set["prevalence"], t_low, t_high, sets)
    seeds.to_csv(RESULTS / "h3_main_per_seed.csv", index=False)
    main_row = summarise(seeds, main_set)
    pd.DataFrame([main_row]).to_csv(RESULTS / "h3_main.csv", index=False)

    sweep = []
    for rho in S["utilization"]:
        st = {"utilization": rho, "readers": S["default_readers"], "prevalence": S["default_prevalence"]}
        sweep.append(summarise(run(rho, st["readers"], st["prevalence"], t_low, t_high, sets), st))
    for prev in S["prevalence"]:
        if prev == S["default_prevalence"]:
            continue
        st = {"utilization": S["main_utilization"], "readers": S["default_readers"], "prevalence": prev}
        sweep.append(summarise(run(st["utilization"], st["readers"], prev, t_low, t_high, sets), st))
    sweep = pd.DataFrame(sweep)
    sweep.to_csv(RESULTS / "h3_sweep.csv", index=False)

    pd.set_option("display.width", 220)
    print(f"cutoffs: Routine below {t_low:.3f}, Urgent at or above {t_high:.3f} (validation Platt probabilities)")
    print(tiers_df.to_string(index=False))
    print("\nMAIN SETTING\n", pd.DataFrame([main_row]).round(3).to_string(index=False))
    print("\nSWEEP (descriptive)\n", sweep.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
