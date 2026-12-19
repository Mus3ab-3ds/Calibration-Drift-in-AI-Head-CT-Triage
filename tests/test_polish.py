"""Tests for feature H (polish), the full-screen layout and the new graphs (score in context, Findings tab).

No real file is touched: missing files are simulated by changing the list in memory.
Run:  python tests/test_polish.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "app"), str(ROOT / ".pydeps")]

import pandas as pd

import app
import charts
import infer_study as inf
import queue_lab as ql
import worklist as wl

D = app.D
BANNED = ("detects", "diagnos", "clinical benefit", "cross-center", "bleed detected", "heatmap")


def visible(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))


def test_nothing_missing_now():
    assert app.missing_files() == []


def test_missing_file_is_detected_and_listed():
    real = D["required_files"]
    D["required_files"] = real + ["outputs/does_not_exist_for_test.json"]
    try:
        gaps = app.missing_files()
    finally:
        D["required_files"] = real
    assert gaps == ["outputs/does_not_exist_for_test.json"]
    page = app.error_html(gaps, "FileNotFoundError: test")
    assert "does_not_exist_for_test.json" in page and "Start_App.bat" in page and 'role="alert"' in page
    assert "1.2.643.5.1.13" not in page


def test_worklist_rows_work_with_keyboard_and_screen_readers():
    page = app.worklist_html(wl.start_queue())
    rows = re.findall(r"<tr data-uid=[^>]*>", page)
    assert rows and all('tabindex="0"' in r and 'role="button"' in r and "aria-label=" in r for r in rows)


def test_every_chart_is_labelled_for_screen_readers():
    card = inf.score_demo_study(inf.pick_demo_studies()[0])
    cur, _ = ql.curve(0.85, 2, 0.10, 10.0)
    svgs = [charts.slab_profile(card), charts.score_context(card, app.validation_probabilities()),
            charts.queue_lab(cur, ql.break_even(cur), ql.point(0.85, 2, 0.10, 10.0, 0.8, cur), 0.767, 0.816), app.findings_html()]
    for s in svgs:
        tags = re.findall(r"<svg [^>]*>", s)
        assert tags and all('role="img"' in t and "aria-label=" in t for t in tags)


def test_quick_start_has_five_lines():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    block = text.split("## Quick start", 1)[1].split("\n## ", 1)[0]
    assert len(re.findall(r"^\d\. ", block, re.M)) == 5


def test_launcher_runs_the_app():
    bat = (ROOT / "Start_App.bat").read_text(encoding="utf-8")
    assert r"python app\app.py" in bat and "127.0.0.1:7860" in bat


def test_full_screen_layout_and_projector_rules_in_head():
    head = app.projector_style()
    assert f"min-width: {D['projector']['min_width_px']}px" in head and f"zoom: {D['projector']['zoom']}" in head
    assert f"{D['layout']['max_width_px']}px" in head and "@container" in head


def test_card_has_two_columns_and_the_context_graph():
    card = inf.score_demo_study(inf.pick_demo_studies()[0])
    page = app.card_html(card)
    assert 'class="cd-cols"' in page and page.count('class="cd-col"') == 2
    assert "Among the validation studies" in page and "No labels are shown" in page


def test_context_graph_counts_are_right():
    card = inf.score_demo_study(inf.pick_demo_studies()[0])
    probs = app.validation_probabilities()
    assert len(probs) == 79
    below = sum(p < card["probability"] for p in probs)
    assert f"higher than {below} of the 79 validation studies" in charts.score_context(card, probs)


def test_findings_use_saved_numbers_only():
    page = app.findings_html()
    h = pd.read_csv(ROOT / "results/sealed_headline.csv").set_index("set")
    for s in ("internal", "shifted"):
        assert f"{app.ci3(h.loc[s, 'auc'])[0]:.3f}" in page and f"{app.ci3(h.loc[s, 'ece'])[0]:.3f}" in page
    for f in ("sealed_headline.csv", "sealed_shift_calibration.csv", "sealed_baseline.csv", "h2_sweep.csv", "h3_main.csv"):
        assert f in page, f
    text = visible(page)
    assert "H1 not supported" in text and "H2 supported" in text and "H3 is untestable" in text
    assert "a check, not a result" in text and "Simulation with assumed values" in text
    assert "1.2.643.5.1.13" not in page
    for w in BANNED:
        assert w not in text.lower(), w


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
