"""Tests for the Queue lab tab. Simulation only; no patient data is read.

Run:  python tests/test_queue_lab.py
"""
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "app"), str(ROOT / ".pydeps")]

import numpy as np
import pandas as pd

import queue_lab as ql
import simulate_queue as sq
from app import lab_html

NUM = ["fifo_bleed_p95", "mean_diff", "ci_low", "ci_high"]


def test_saved_setting_shows_the_saved_rows():
    cur, src = ql.curve(0.85, 2, 0.10, 10.0)
    saved = pd.read_csv(ROOT / "results/h2_sweep.csv")
    saved = saved[(saved.utilization == 0.85) & (saved.readers == 2) & (saved.prevalence == 0.10)].sort_values("auc")
    assert src == "saved" and len(cur) == len(ql.SIM["auc_grid"])
    assert np.allclose(cur[NUM].to_numpy(), saved[NUM].to_numpy())


def test_live_run_reproduces_a_saved_setting():
    # Same simulator, same seeds: a live run of a saved setting must give the saved numbers.
    saved, _ = ql.curve(0.70, 3, 0.10, 10.0)
    live = ql.live_curve(0.70, 3, 0.10, 10.0)
    assert np.abs(live[NUM].to_numpy() - saved[NUM].to_numpy()).max() <= ql.LAB["match_tolerance"]


def test_read_time_sweep_is_found_too():
    cur, src = ql.curve(0.85, 2, 0.10, 5.0)
    assert src == "saved"


def test_unsaved_setting_runs_live_and_is_cached():
    t = time.time()
    cur, src = ql.curve(0.75, 3, 0.15, 12.0)
    first = time.time() - t
    t = time.time()
    ql.curve(0.75, 3, 0.15, 12.0)
    assert src == "live" and len(cur) == len(ql.SIM["auc_grid"])
    assert time.time() - t < first / 10  # second call comes from the cache


def test_break_even_uses_the_preregistered_rule():
    cur, _ = ql.curve(0.85, 2, 0.10, 10.0)
    be = pd.read_csv(ROOT / "results/h2_break_even.csv")
    want = be[(be.utilization == 0.85) & (be.readers == 2) & (be.prevalence == 0.10)].break_even_auc.iloc[0]
    assert ql.break_even(cur) == want == sq.break_even(cur)


def test_off_grid_auc_gets_its_own_cell():
    cur, _ = ql.curve(0.85, 2, 0.10, 10.0)
    pt = ql.point(0.85, 2, 0.10, 10.0, 0.83, cur)
    assert abs(pt["auc"] - 0.83) < 1e-9 and pt["ci_low"] <= pt["mean_diff"] <= pt["ci_high"]


def test_page_wording_and_labels():
    page = lab_html(0.85, 2, 10.0, 10, 0.80)
    text = re.sub(r"<[^>]+>", " ", page)
    assert "Simulation with assumed values" in text and "Saved project result" in text
    assert "Exploration, not a preregistered result" in re.sub(r"<[^>]+>", " ", lab_html(0.75, 3, 12.0, 15, 0.80))
    for word in ("detects", "diagnos", "clinical benefit", "time saved", "patients will"):
        assert word not in text.lower(), word
    assert 'role="img"' in page and "aria-label=" in page


def test_sliders_cover_the_preregistered_sweep():
    L, S = ql.LAB, ql.SIM
    assert L["utilization"]["min"] <= min(S["utilization"]) and L["utilization"]["max"] >= max(S["utilization"])
    assert L["readers"]["min"] <= min(S["readers"]) and L["readers"]["max"] >= max(S["readers"])
    assert L["prevalence_pct"]["min"] <= 100 * min(S["prevalence"]) and L["prevalence_pct"]["max"] >= 100 * max(S["prevalence"])
    assert L["median_read_min"]["min"] <= min(S["read_time_median_sweep"]) and L["median_read_min"]["max"] >= max(S["read_time_median_sweep"])


if __name__ == "__main__":
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("PASS", name)
            except Exception as e:
                failed += 1
                print("FAIL", name, repr(e)[:300])
    sys.exit(1 if failed else 0)
