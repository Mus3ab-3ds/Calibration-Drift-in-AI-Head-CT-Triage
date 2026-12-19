"""Post-hoc analyses on the real scores (PREREGISTRATION.md deviations 5 and 6). Descriptive only.

5: benefit of plain raw-score sorting next to the tiered policy, for internal and shifted scores.
6: shifted set recalibrated AND tier cutoffs re-derived on it with the same rule, both by cross-fitting.
Same main setting and sweep as H3. Does not replace the preregistered H3 result (untestable).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold

from metrics import apply_platt, fit_platt
from simulate_h3 import S, cutoffs, tiers
from simulate_queue import bootstrap_ci, make_scenario, outcomes, simulate

OUT, RESULTS = ROOT / "outputs", ROOT / "results"


def crossfit_tiers(logit, y, seed=42):
    """Per fold: Platt and both cutoffs fitted on the other folds (same rules as validation), applied here."""
    t = np.zeros(len(y), dtype=int)
    for fit, score in StratifiedKFold(5, shuffle=True, random_state=seed).split(logit, y):
        ab = fit_platt(logit[fit], y[fit])
        p_fit, p_score = apply_platt(logit[fit], ab), apply_platt(logit[score], ab)
        low = np.quantile(p_fit[y[fit] == 1], 0.05, method="lower")
        high = np.quantile(p_fit[y[fit] == 0], 0.90, method="higher")
        t[score] = tiers(p_score, low, high)
    return t


def policies():
    """Priority values per study for each policy. Larger = read first."""
    platt = json.loads((OUT / "platt.json").read_text())
    ab = (platt["scale"], platt["bias"])
    low, high = cutoffs()
    i = pd.read_csv(OUT / "logits_internal.csv")
    s = pd.read_csv(OUT / "logits_shifted.csv")
    cross_p = np.load(OUT / "shifted_crossfit_p.npy")
    yi, ys = i.hemorrhage.to_numpy(), s.hemorrhage.to_numpy()
    return {
        "internal: raw-score sort": ("internal", yi, i.logit.to_numpy()),
        "internal: tiered": ("internal", yi, tiers(apply_platt(i.logit.to_numpy(), ab), low, high).astype(float)),
        "shifted: raw-score sort": ("shifted", ys, s.logit.to_numpy()),
        "shifted: tiered, validation calibration": ("shifted", ys, tiers(apply_platt(s.logit.to_numpy(), ab), low, high).astype(float)),
        "shifted: tiered, recalibrated (H3 B2)": ("shifted", ys, tiers(cross_p, low, high).astype(float)),
        "shifted: tiered, recalibrated + re-derived cutoffs (post-hoc)": ("shifted", ys, crossfit_tiers(s.logit.to_numpy(), ys).astype(float)),
    }


def run(rho, prevalence, pols):
    """Benefit (FIFO P95 minus policy P95) per seed and policy, paired within each source."""
    rows = []
    for seed in range(S["n_seeds"]):
        sc = make_scenario(seed, S["n_cases"], rho, S["default_readers"], prevalence, S["read_time_median_min"], S["read_time_sigma"])
        lab = sc["labels"]
        fifo = outcomes(simulate(sc["arrivals"], sc["read"], S["default_readers"]), lab, S["burn_in"], S["target_time_min"])["bleed_p95"]
        rng = np.random.default_rng([seed, 7])
        picks, row = {}, {"seed": seed}
        for name, (src, y, prio) in pols.items():
            if src not in picks:
                pos, neg = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
                picks[src] = np.where(lab, rng.choice(pos, len(lab)), rng.choice(neg, len(lab)))
            res = outcomes(simulate(sc["arrivals"], sc["read"], S["default_readers"], prio[picks[src]]), lab, S["burn_in"], S["target_time_min"])
            row[name] = fifo - res["bleed_p95"]
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    pols = policies()
    settings = [(r, S["default_prevalence"]) for r in S["utilization"]] + [(S["main_utilization"], p) for p in S["prevalence"] if p != S["default_prevalence"]]
    out = []
    for rho, prev in settings:
        d = run(rho, prev, pols)
        for name in pols:
            lo, hi = bootstrap_ci(d[name], S["n_boot"], 0)
            out.append({"utilization": rho, "prevalence": prev, "policy": name, "benefit_min": d[name].mean(), "ci_low": lo, "ci_high": hi})
        if rho == S["main_utilization"] and prev == S["default_prevalence"]:
            d.to_csv(RESULTS / "posthoc_policies_main_per_seed.csv", index=False)
            g = d["shifted: tiered, recalibrated + re-derived cutoffs (post-hoc)"] - d["shifted: tiered, validation calibration"]
            lo, hi = bootstrap_ci(g, S["n_boot"], 0)
            print(f"post-hoc: re-derived minus validation-calibrated tiers (shifted): {g.mean():.1f} min [{lo:.1f}, {hi:.1f}]")
    out = pd.DataFrame(out)
    out.to_csv(RESULTS / "posthoc_policies.csv", index=False)
    pd.set_option("display.width", 200)
    main = out[(out.utilization == S["main_utilization"]) & (out.prevalence == S["default_prevalence"])]
    print("MAIN SETTING (post-hoc, descriptive)\n", main.round(1).to_string(index=False))
    print("\nSWEEP\n", out.pivot_table(index=["utilization", "prevalence"], columns="policy", values="benefit_min").round(1).to_string())


if __name__ == "__main__":
    main()
