"""Queue simulator for triage policies (brief section 6).

Patients arrive at random, readers read one scan at a time, and a policy decides
who is read next. Scoring and queue order are kept separate: this file only ever
receives scores, it never trains or runs a model.

Every parameter here is an assumption, not a hospital measurement.
"""
import argparse
import heapq
import sys
from pathlib import Path

# This Python ignores PYTHONPATH, so point it at the repo's packages here.
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / ".pydeps")]

import numpy as np
import pandas as pd
import yaml
from scipy.stats import norm


def make_scenario(seed, n, rho, readers, prevalence, median, sigma, service="lognormal"):
    """Create arrivals, read times and true labels. Policies compared on the same seed see the same patients."""
    rng = np.random.default_rng(seed)
    if service == "lognormal":
        read = rng.lognormal(np.log(median), sigma, n)
        mean_read = median * np.exp(sigma**2 / 2)
    elif service == "exponential":  # only used to check the code against queueing theory
        read = rng.exponential(median, n)
        mean_read = median
    else:
        raise ValueError(service)
    # rho = lambda * E[read time] / readers, so lambda follows from the chosen load.
    rate = rho * readers / mean_read
    arrivals = np.cumsum(rng.exponential(1 / rate, n))
    labels = rng.random(n) < prevalence
    return {"arrivals": arrivals, "read": read, "labels": labels, "readers": readers}


def auc_to_d(auc):
    """Binormal model: positives ~ N(d, 1), negatives ~ N(0, 1), so AUC = Phi(d / sqrt(2))."""
    return np.sqrt(2) * norm.ppf(auc)


def synthetic_scores(labels, auc, seed):
    """Scores with a chosen AUC. The seed stream is separate so scores never disturb arrivals."""
    rng = np.random.default_rng([seed, 1])
    return rng.normal(0, 1, len(labels)) + auc_to_d(auc) * labels


def simulate(arrivals, read, readers, priority=None):
    """Run the queue and return each patient's wait before their read starts.

    priority: larger is read first; ties and None fall back to arrival order (FIFO).
    A read in progress is never interrupted.
    """
    n = len(arrivals)
    keys = np.zeros(n) if priority is None else -np.asarray(priority, dtype=float)
    free_at = [0.0] * readers  # time each reader becomes free
    heapq.heapify(free_at)
    waiting = []
    wait = np.empty(n)
    next_arrival = 0
    done = 0
    while done < n:
        now = heapq.heappop(free_at)  # the next reader to become available
        if not waiting and next_arrival < n and arrivals[next_arrival] > now:
            now = arrivals[next_arrival]  # reader sits idle until the next patient arrives
        while next_arrival < n and arrivals[next_arrival] <= now:
            heapq.heappush(waiting, (keys[next_arrival], next_arrival))
            next_arrival += 1
        _, i = heapq.heappop(waiting)
        wait[i] = now - arrivals[i]
        heapq.heappush(free_at, now + read[i])
        done += 1
    return wait


def outcomes(wait, labels, burn_in, target):
    """Outcomes after dropping the first cases, when the queue is still unrealistically empty."""
    w, y = wait[burn_in:], labels[burn_in:]
    bleed, other = w[y], w[~y]
    if len(bleed) == 0:
        return {"bleed_p95": np.nan, "bleed_mean": np.nan, "bleed_within_t": np.nan, "nonbleed_max": float(other.max())}
    return {
        "bleed_p95": float(np.percentile(bleed, 95)),
        "bleed_mean": float(bleed.mean()),
        "bleed_within_t": float((bleed <= target).mean()),
        "nonbleed_max": float(other.max()) if len(other) else np.nan,
    }


def bootstrap_ci(x, n_boot, seed):
    """95% CI for the mean of paired differences, resampling seeds."""
    rng = np.random.default_rng(seed)
    x = np.asarray(x)
    means = x[rng.integers(0, len(x), (n_boot, len(x)))].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def run_cell(cfg, rho, readers, prevalence, auc, median=None):
    """Score-priority vs FIFO on paired seeds for one combination of settings."""
    median = cfg["read_time_median_min"] if median is None else median
    diffs, fifo_vals, within = [], [], {t: [] for t in cfg["target_time_sweep"]}
    for seed in range(cfg["n_seeds"]):
        sc = make_scenario(seed, cfg["n_cases"], rho, readers, prevalence, median, cfg["read_time_sigma"])
        fifo = simulate(sc["arrivals"], sc["read"], readers)
        scored = simulate(sc["arrivals"], sc["read"], readers, synthetic_scores(sc["labels"], auc, seed))
        a = outcomes(fifo, sc["labels"], cfg["burn_in"], cfg["target_time_min"])
        b = outcomes(scored, sc["labels"], cfg["burn_in"], cfg["target_time_min"])
        diffs.append(b["bleed_p95"] - a["bleed_p95"])
        fifo_vals.append(a["bleed_p95"])
        for t in within:
            within[t].append(outcomes(scored, sc["labels"], cfg["burn_in"], t)["bleed_within_t"]
                             - outcomes(fifo, sc["labels"], cfg["burn_in"], t)["bleed_within_t"])
    low, high = bootstrap_ci(diffs, cfg["n_boot"], 0)
    row = {
        "utilization": rho, "readers": readers, "prevalence": prevalence, "median_read_min": median, "auc": auc,
        "fifo_bleed_p95": float(np.mean(fifo_vals)), "mean_diff": float(np.mean(diffs)),
        "ci_low": low, "ci_high": high, "beats_fifo": high < 0,
    }
    for t, v in within.items():
        row[f"within_{int(t)}min_gain"] = float(np.nanmean(v))
    return row


def break_even(cells):
    """Lowest AUC from which this AUC and every higher one beat FIFO with a CI excluding zero."""
    cells = cells.sort_values("auc")
    wins = cells["beats_fifo"].to_numpy()
    for i in range(len(wins)):
        if wins[i:].all():
            return float(cells["auc"].iloc[i])
    return np.nan


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--smoke", action="store_true", help="tiny run to check the code; numbers are not results")
    args = parser.parse_args()
    root = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    cfg = root["simulator"]
    if args.smoke:
        cfg = {**cfg, "n_seeds": 3, "n_boot": 100}
        grid = [(0.8, cfg["default_readers"], cfg["default_prevalence"], a) for a in (0.6, 0.95)]
    else:
        # Load x prevalence at the default reader count, then load x readers at the default prevalence.
        main_grid = {(r, cfg["default_readers"], p) for r in cfg["utilization"] for p in cfg["prevalence"]}
        reader_grid = {(r, c, cfg["default_prevalence"]) for r in cfg["utilization"] for c in cfg["readers"]}
        grid = [(r, c, p, a) for (r, c, p) in sorted(main_grid | reader_grid) for a in cfg["auc_grid"]]
    rows = pd.DataFrame([run_cell(cfg, *g) for g in grid])
    if args.smoke:
        print("SMOKE TEST ONLY, NOT RESULTS")
        print(rows.to_string(index=False))
        return
    out = Path(root["paths"]["results"])
    rows.to_csv(out / "h2_sweep.csv", index=False)
    keys = ["utilization", "readers", "prevalence"]
    summary = [{**dict(zip(keys, k)), "break_even_auc": break_even(g)} for k, g in rows.groupby(keys)]
    pd.DataFrame(summary).to_csv(out / "h2_break_even.csv", index=False)
    # Read-time sweep at the main setting. All values are assumptions.
    med = pd.DataFrame([run_cell(cfg, cfg["main_utilization"], cfg["default_readers"], cfg["default_prevalence"], a, m)
                        for m in cfg["read_time_median_sweep"] for a in cfg["auc_grid"]])
    med.to_csv(out / "h2_median_sweep.csv", index=False)
    pd.DataFrame([{"median_read_min": m, "break_even_auc": break_even(g)} for m, g in med.groupby("median_read_min")]).to_csv(out / "h2_break_even_median.csv", index=False)
    print(pd.DataFrame(summary).to_string(index=False))


if __name__ == "__main__":
    main()
