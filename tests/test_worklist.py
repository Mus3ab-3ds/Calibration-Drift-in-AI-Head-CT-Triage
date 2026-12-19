"""Tests for the Worklist tab. Validation studies only; only the split column of splits.csv is read for sealed checks.

Run:  python tests/test_worklist.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "app"), str(ROOT / ".pydeps")]

import pandas as pd

import simulate_h3
import worklist as wl
from app import worklist_html

W = wl.W
SPLITS = pd.read_csv(ROOT / "data/splits.csv", usecols=["study_uid", "split"])


def fake_card(uid, p, tier="Uncertain"):
    """A scored-study stand-in with the fields a real card has (no label field, like real cards)."""
    return {"study_uid": uid, "probability": p, "tier": tier, "origin_note": "", "score": 0.0}


def fake_queue(probs):
    return [wl.row_from_card(fake_card(f"9.9.{i}", p), i + 1, "cached validation") for i, p in enumerate(probs)]


def test_sorted_by_probability_then_arrival():
    q = fake_queue([0.30, 0.80, 0.30, 0.10, 0.80])
    got = [(r["probability"], r["arrival"]) for r in wl.sorted_view(q)]
    assert got == [(0.80, 2), (0.80, 5), (0.30, 1), (0.30, 3), (0.10, 4)], got


def test_fifo_is_arrival_order():
    q = fake_queue([0.30, 0.80, 0.30, 0.10, 0.80])
    shuffled = list(reversed(q))
    assert [r["arrival"] for r in wl.fifo_view(shuffled)] == [1, 2, 3, 4, 5]


def test_start_queue_is_validation_only_and_fixed():
    q1, q2 = wl.start_queue(), wl.start_queue()
    split = dict(zip(SPLITS.study_uid, SPLITS.split))
    assert len(q1) == W["start_size"]
    assert {split[r["study_uid"]] for r in q1} == {"val"}
    assert [r["study_uid"] for r in q1] == [r["study_uid"] for r in q2]  # seeded: same queue every time
    assert [r["arrival"] for r in q1] == list(range(1, W["start_size"] + 1))


def test_no_sealed_study_can_join():
    q = wl.start_queue()
    for split in ("test", "shifted"):
        uid = SPLITS.loc[SPLITS.split == split, "study_uid"].iloc[0]
        try:
            wl.add(q, fake_card(uid, 0.5))
        except wl.QueueRefusal:
            continue
        raise AssertionError(f"{split} study was queued")


def test_train_study_joins_with_its_note():
    uid = SPLITS.loc[SPLITS.split == "train", "study_uid"].iloc[0]
    q = wl.add(wl.start_queue(), fake_card(uid, 0.5))
    assert q[-1]["note"] == "Model was trained on this scan, score is optimistic"
    assert "Model was trained on this scan, score is optimistic" in worklist_html(q)


def test_label_never_in_worklist():
    q = wl.start_queue()
    for r in q:
        assert "hemorrhage" not in r and "hemorrhage" not in r["card"] and "label" not in r["card"]
    for name in ("sorted", "fifo"):
        text = re.sub(r"<[^>]+>", " ", worklist_html(q, name)).lower()  # visible text only
        for word in ("hemorrhage", "bleed", "label", "normal"):
            assert word not in text, word


def test_duplicates_refused():
    q = wl.start_queue()
    try:
        wl.add(q, q[0]["card"])
    except wl.QueueRefusal:
        return
    raise AssertionError("duplicate queued")


def test_cap():
    q = fake_queue([0.5] * (W["cap"] - 1))
    q = wl.add(q, fake_card("8.8.1", 0.4))  # fills the queue
    assert len(q) == W["cap"]
    try:
        wl.add(q, fake_card("8.8.2", 0.4))
    except wl.QueueRefusal:
        return
    raise AssertionError("cap exceeded")


def test_new_study_lands_in_the_right_place():
    q = wl.start_queue()
    probs = sorted((r["probability"] for r in q), reverse=True)
    p = (probs[2] + probs[3]) / 2  # between the 3rd and 4th highest
    q = wl.add(q, fake_card("7.7.7", p))
    assert wl.position(q, "7.7.7", "sorted") == 4
    assert wl.position(q, "7.7.7", "fifo") == len(q)


def test_cutoffs_come_from_simulate_h3():
    lo, hi = simulate_h3.cutoffs()
    assert wl.cutoff_values() == (lo, hi)
    text = worklist_html(wl.start_queue())
    assert f"{lo:.3f}" in text and f"{hi:.3f}" in text
    for f in ("src/worklist.py", "app/app.py"):  # never typed in
        src = (ROOT / f).read_text(encoding="utf-8")
        assert "0.149" not in src and "0.612" not in src, f


def test_views_are_labelled():
    q = wl.start_queue()
    assert "Sorted by calibrated probability, highest first" in worklist_html(q, "sorted")
    assert "FIFO view" in worklist_html(q, "fifo")
    assert W["label"] in worklist_html(q)
    for word in ("minute", "wait time:", "time saved"):
        assert word not in worklist_html(q).lower().replace("no wait times are shown", ""), word


if __name__ == "__main__":
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("PASS", name)
            except Exception as e:  # show the real failure, keep going
                failed += 1
                print("FAIL", name, repr(e)[:300])
    sys.exit(1 if failed else 0)
