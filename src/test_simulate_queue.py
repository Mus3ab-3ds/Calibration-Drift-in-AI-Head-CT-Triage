"""Check the simulator against results known from queueing theory.

Exponential read times make exact formulas available. The study itself uses lognormal read times.
"""
import sys
from pathlib import Path

# This Python ignores PYTHONPATH, so point it at the repo's packages here.
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / ".pydeps")]

import numpy as np

from simulate_queue import auc_to_d, make_scenario, simulate, synthetic_scores

N = 200_000
BURN = 5_000
TOL = 0.03  # allowed relative error for long simulated runs


def close(simulated, theory, label):
    error = abs(simulated - theory) / theory
    print(f"{label:48} simulated={simulated:8.3f} theory={theory:8.3f} error={error:.2%}")
    assert error < TOL, label


def test_mm1_fifo():
    # One reader, FIFO: mean wait = rho / (mu - lambda), with mu = 1 / mean read time.
    rho, mean_read = 0.8, 1.0
    sc = make_scenario(1, N, rho, 1, 0.1, mean_read, 0, service="exponential")
    w = simulate(sc["arrivals"], sc["read"], 1)
    close(w[BURN:].mean(), rho / (1 / mean_read - rho / mean_read), "M/M/1 FIFO mean wait")


def test_mm2_fifo():
    # Two readers (Erlang C formula): mean wait = C(2, a) * mean_read / (2 * (1 - rho)), with a = 2 * rho.
    rho, mean_read = 0.8, 1.0
    a = 2 * rho
    erlang_c = (a**2 / (2 * (1 - rho))) / (1 + a + a**2 / (2 * (1 - rho)))
    sc = make_scenario(2, N, rho, 2, 0.1, mean_read, 0, service="exponential")
    w = simulate(sc["arrivals"], sc["read"], 2)
    close(w[BURN:].mean(), erlang_c * mean_read / (2 * (1 - rho)), "M/M/2 FIFO mean wait")


def test_conservation():
    # Reordering that ignores read time cannot change the average wait over all patients.
    sc = make_scenario(3, N, 0.8, 1, 0.1, 1.0, 0, service="exponential")
    fifo = simulate(sc["arrivals"], sc["read"], 1)
    scored = simulate(sc["arrivals"], sc["read"], 1, synthetic_scores(sc["labels"], 0.9, 3))
    close(scored[BURN:].mean(), fifo[BURN:].mean(), "Conservation: mean wait, score vs FIFO")


def test_two_class_priority():
    # Perfect ranking is two-class non-preemptive priority. Bleeds wait R / (1 - rho_bleed),
    # where R = rho * mean_read is the mean remaining work with exponential reads.
    rho, p, mean_read = 0.8, 0.2, 1.0
    sc = make_scenario(4, N, rho, 1, p, mean_read, 0, service="exponential")
    w = simulate(sc["arrivals"], sc["read"], 1, sc["labels"].astype(float))
    y = sc["labels"][BURN:]
    r = rho * mean_read
    close(w[BURN:][y].mean(), r / (1 - rho * p), "Priority: bleed mean wait")
    close(w[BURN:][~y].mean(), r / ((1 - rho * p) * (1 - rho)), "Priority: non-bleed mean wait")


def test_synthetic_auc():
    # The score generator must hit the requested AUC. AUC = chance a bleed outscores a non-bleed.
    y = np.random.default_rng(5).random(N) < 0.3
    for target in (0.6, 0.8, 0.95):
        s = synthetic_scores(y, target, 5)
        rng = np.random.default_rng(6)
        pos, neg = rng.choice(s[y], N), rng.choice(s[~y], N)
        close((pos > neg).mean(), target, f"Synthetic AUC {target}")
    assert abs(auc_to_d(0.5)) < 1e-12


def test_pairing():
    # The same seed must produce the same patients, whatever the prevalence-independent policy does.
    a = make_scenario(7, 100, 0.8, 2, 0.1, 10, 0.5)
    b = make_scenario(7, 100, 0.8, 2, 0.1, 10, 0.5)
    assert (a["arrivals"] == b["arrivals"]).all() and (a["read"] == b["read"]).all() and (a["labels"] == b["labels"]).all()
    print("Pairing: identical patients for identical seeds")


def test_nobody_lost():
    # Waits are never negative, and readers never start before a patient arrives.
    sc = make_scenario(8, 5000, 0.95, 3, 0.2, 10, 0.5)
    w = simulate(sc["arrivals"], sc["read"], 3, synthetic_scores(sc["labels"], 0.8, 8))
    assert (w >= 0).all() and len(w) == 5000
    print("Sanity: all patients read, no negative waits")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ALL TESTS PASSED")
