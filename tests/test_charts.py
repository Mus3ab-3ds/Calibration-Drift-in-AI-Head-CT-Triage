"""Tests for the charts on the report card. Validation studies only.

Run:  python tests/test_charts.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "app"), str(ROOT / ".pydeps")]

import numpy as np

import charts
import infer_study as inf
from app import card_html

BANNED = ("bleed detected", "no bleed", "detects", "diagnos", "clinical benefit", "heatmap", "grad-cam", "location of")


def cards():
    return [inf.score_demo_study(uid) for uid in inf.pick_demo_studies()]


def visible(html_text):
    return re.sub(r"<[^>]+>", " ", html_text).lower()


def test_profile_has_every_scored_slab():
    for c in cards():
        prof = c["slab_profile"]
        assert len(prof) == c["n_slabs_used"]
        assert len({s["slab_index"] for s in prof}) == len(prof)
        # The top-3 table is the top of the same list.
        best = sorted(prof, key=lambda s: -s["slab_score"])[:len(c["top_slabs"])]
        assert [s["slab_index"] for s in best] == [s["slab_index"] for s in c["top_slabs"]]


def test_profile_chart_draws_one_bar_per_slab_and_fills_the_top_k():
    for c in cards():
        svg = charts.slab_profile(c)
        bars = re.findall(r"<rect [^>]*>", svg)
        assert len(bars) == c["n_slabs_used"]
        filled = [b for b in bars if f'fill="{charts.C["navy"]}"' in b]
        assert len(filled) == min(c["k"], c["n_slabs_used"])
        assert 'role="img"' in svg and "aria-label=" in svg


def test_filled_bars_are_the_highest_slab_scores():
    c = cards()[0]
    svg = charts.slab_profile(c)
    titles = re.findall(r"<title>Slab (\d+), z [-\d.]+ mm, slab score ([-\d.]+)( \(one of the top \d+\))?</title>", svg)
    top = {int(i) for i, _, flag in titles if flag}
    want = {s["slab_index"] for s in sorted(c["slab_profile"], key=lambda s: -s["slab_score"])[:c["k"]]}
    assert top == want


def test_short_series_fills_all_bars():
    c = dict(cards()[0])
    c["slab_profile"] = c["slab_profile"][:4]
    svg = charts.slab_profile(c)
    assert len(re.findall(f'<rect [^>]*fill="{charts.C["navy"]}"', svg)) == 4


def test_chart_wording_and_card_placement():
    for c in cards():
        text = visible(charts.slab_profile(c))
        assert "not where anything is" in text
        for word in BANNED + ("hemorrhage", "label"):
            assert word not in text, word
        page = card_html(c)
        assert "Slab score profile" in page
        for word in BANNED:
            assert word not in visible(page), word


def test_profile_does_not_change_the_score():
    saved = inf.saved_validation_scores()
    for c in cards():
        assert abs(c["score"] - saved.saved_score[c["study_uid"]]) <= inf.D["match_tolerance"]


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
