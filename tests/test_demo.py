"""Tests for the demo app. Validation studies only; the sealed sets are never read.

Run:  python tests/test_demo.py     (also works with pytest if it is installed)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "app"), str(ROOT / "tests"), str(ROOT / ".pydeps")]

import numpy as np
import pandas as pd

import infer_study as inf
from app import card_html
from check_contrast import check

D = inf.D
T_LOW, T_HIGH = inf.load_recipe()[3:]


def test_cutoffs_are_the_preregistered_ones():
    # The poster quotes them to 3 decimals (reports/poster_numbers.csv).
    assert round(T_LOW, 3) == 0.149 and round(T_HIGH, 3) == 0.612


def test_tier_rule_on_the_boundaries():
    # Urgent if p >= t_high, Routine if p < t_low, otherwise Uncertain.
    assert inf.tier_of(T_HIGH) == "Urgent"
    assert inf.tier_of(np.nextafter(T_HIGH, 0)) == "Uncertain"
    assert inf.tier_of(T_LOW) == "Uncertain"
    assert inf.tier_of(np.nextafter(T_LOW, 0)) == "Routine"
    assert inf.tier_of(0.0) == "Routine" and inf.tier_of(1.0) == "Urgent"


def test_rounded_poster_cutoffs_fall_where_expected():
    # 0.149 and 0.612 as printed are slightly ABOVE the exact cutoffs (0.14878 and 0.61200).
    assert inf.tier_of(0.149) == "Uncertain"
    assert inf.tier_of(0.612) == "Urgent"


def test_app_matches_saved_values_for_all_validation_studies():
    t = inf.match_table()
    assert len(t) == 79
    assert t.match.all(), t[~t.match]


def test_demo_studies_cover_all_tiers_and_both_labels():
    picks = inf.pick_demo_studies()
    saved = inf.saved_validation_scores().loc[picks]
    assert 3 <= len(picks) <= 4 and len(set(picks)) == len(picks)
    assert {inf.tier_of(p) for p in saved.saved_probability} == {"Urgent", "Uncertain", "Routine"}
    assert set(saved.hemorrhage) == {0, 1}


def test_sealed_studies_are_refused():
    # Only the split column is read here, never a sealed score or feature file.
    splits = pd.read_csv(inf.ROOT / inf.CFG["paths"]["splits"])
    for split in ("test", "shifted", "train"):
        uid = splits.loc[splits.split == split, "study_uid"].iloc[0]
        try:
            inf.score_demo_study(uid)
        except ValueError:
            continue
        raise AssertionError(f"a {split} study was scored")


def test_card_wording():
    for uid in inf.pick_demo_studies():
        card = inf.score_demo_study(uid)
        text = card_html(card).lower()
        # The disclaimer follows the config switch (off 2026-11-10, back on 2026-11-11).
        assert (D["banner"].lower() in text) == D["show_banner"]
        assert f">{card['tier'].lower()}<" in text  # tier word, next to its shape and colour
        assert D["tiers"][card["tier"]]["sentence"].lower() in text
        assert D["tiers"][card["tier"]]["shape"] in text
        assert f"{card['probability']:.2f}" in text and f"{card['score']:.2f}" in text
        assert len(card["top_slabs"]) == D["top_slabs"]
        for banned in ("bleed detected", "no bleed", "grad-cam", "heatmap", "diagnos"):
            assert banned not in text, banned


def test_contrast():
    for what, fg, bg, r in check():
        assert r >= inf.CFG["design"]["min_contrast"], (what, fg, bg, r)


def test_disclaimer_follows_the_switch():
    # The disclaimer note sits at the top of the page when demo.show_banner is true (user turned it off on 2026-11-11).
    from app import top_html
    assert (D["banner"] in top_html()) == D["show_banner"]


def test_no_colour_typed_in_app_code():
    # Design rule: every colour comes from config.yaml (design:), none typed in code.
    import re
    for f in ["app/app.py", "app/charts.py", "app/shot.py", "app/make_screenshots.py", "app/make_live_screenshot.py"]:
        src = (inf.ROOT / f).read_text(encoding="utf-8")
        assert not re.search(r"#[0-9A-Fa-f]{6}", src), f


def test_tier_colours_follow_the_poster():
    # Routine blue, Uncertain amber, Urgent red; no green tier.
    T = inf.CFG["design"]["tiers"]
    for name, t in T.items():
        r, g, b = (int(t["fill"][i:i + 2], 16) for i in (1, 3, 5))
        assert not (g > r and g > b), name
    assert set(T) == set(D["tiers"])



def test_app_starts_as_a_script():
    # Run app/app.py the way a user does (this Python does not add the script's folder to the import path).
    import subprocess
    code = "import runpy; runpy.run_path(r'%s', run_name='check')" % (inf.ROOT / "app" / "app.py")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-400:]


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
