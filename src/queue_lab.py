"""Queue lab: FIFO vs AI-score ordering for one hospital setting, across AI quality (AUC).

Simulation with assumed values. Nothing is re-implemented: every cell comes from simulate_queue.run_cell (same seeds,
same arrivals, same read times as the H2 sweep), and the break-even rule is simulate_queue.break_even.
- If the setting is one the project already saved (results/h2_sweep.csv, results/h2_median_sweep.csv), the saved rows
  are shown: those are the preregistered results.
- Otherwise the simulator runs live. Those curves are exploration, not results. They are cached in memory only.
"""
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import numpy as np
import pandas as pd
import yaml

import simulate_queue as sq

CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
SIM = CFG["simulator"]
LAB = CFG["demo"]["queue_lab"]
RES = ROOT / CFG["paths"]["results"]
COLS = ["utilization", "readers", "prevalence", "median_read_min", "auc", "fifo_bleed_p95", "mean_diff", "ci_low", "ci_high", "beats_fifo"]


def defaults():
    """Slider start values: the preregistered main setting."""
    return {"utilization": SIM["main_utilization"], "readers": SIM["default_readers"], "median_read_min": SIM["read_time_median_min"],
            "prevalence_pct": round(SIM["default_prevalence"] * 100), "auc": LAB["auc"]["default"]}


def key(rho, readers, prevalence, median):
    """Rounded setting, so a slider value like 0.8500000001 matches 0.85."""
    return round(float(rho), 4), int(readers), round(float(prevalence), 4), round(float(median), 4)


@lru_cache(maxsize=1)
def saved_table():
    """Every simulated cell the project saved, from both sweep files."""
    a = pd.read_csv(RES / "h2_sweep.csv")
    b = pd.read_csv(RES / "h2_median_sweep.csv")
    t = pd.concat([a, b], ignore_index=True)
    return t.drop_duplicates(["utilization", "readers", "prevalence", "median_read_min", "auc"])[COLS]


def saved_curve(rho, readers, prevalence, median):
    """Saved rows for this setting (all AUC values), or None if the project never simulated it."""
    r, c, p, m = key(rho, readers, prevalence, median)
    t = saved_table()
    hit = t[np.isclose(t.utilization, r) & (t.readers == c) & np.isclose(t.prevalence, p) & np.isclose(t.median_read_min, m)]
    return hit.sort_values("auc").reset_index(drop=True) if len(hit) == len(SIM["auc_grid"]) else None


@lru_cache(maxsize=LAB["cache_size"])
def live_cell(rho, readers, prevalence, median, auc):
    """One cell from the project's simulator (deterministic: fixed seeds), cached for the life of the app."""
    row = sq.run_cell(SIM, rho, readers, prevalence, auc, median)
    return tuple(row[c] for c in COLS)


def live_curve(rho, readers, prevalence, median, progress=None):
    r, c, p, m = key(rho, readers, prevalence, median)
    rows = []
    for i, auc in enumerate(SIM["auc_grid"]):
        if progress:
            progress((i, len(SIM["auc_grid"])), desc=f"Simulating AUC {auc:.2f} (50 paired seeds)")
        rows.append(live_cell(r, c, p, m, round(float(auc), 4)))
    return pd.DataFrame(rows, columns=COLS)


def curve(rho, readers, prevalence, median, progress=None):
    """(curve, source): saved rows if they exist, else a live run."""
    saved = saved_curve(rho, readers, prevalence, median)
    if saved is not None:
        return saved, "saved"
    return live_curve(rho, readers, prevalence, median, progress), "live"


def point(rho, readers, prevalence, median, auc, cur):
    """The read-out at the chosen AUC: a curve row if AUC is on the grid, else one more live cell."""
    hit = cur[np.isclose(cur.auc, auc)]
    if len(hit):
        return hit.iloc[0].to_dict()
    r, c, p, m = key(rho, readers, prevalence, median)
    return dict(zip(COLS, live_cell(r, c, p, m, round(float(auc), 4))))


def break_even(cur):
    """The preregistered rule (simulate_queue.break_even); NaN when no AUC in the grid qualifies."""
    return sq.break_even(cur)


def verdict(row):
    """Plain words for one cell, from its paired 95% CI."""
    if row["ci_high"] < 0:
        return "AI order is faster for the slowest bleeds (interval below 0)"
    if row["ci_low"] > 0:
        return "AI order is slower than FIFO (interval above 0)"
    return "No clear difference from FIFO (interval includes 0)"
