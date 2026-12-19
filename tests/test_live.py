"""Tests for live mode: study-origin notes and the sealed-set refusal.

These tests read only the split column of data/splits.csv. No sealed score, feature or DICOM file is read.
Run:  python tests/test_live.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "app"), str(ROOT / ".pydeps")]

import pandas as pd

import infer_dicom as live
from app import card_html, show_live

L = live.L
SPLITS = pd.read_csv(ROOT / "data/splits.csv", usecols=["study_uid", "split"])


def first(split):
    return SPLITS.loc[SPLITS.split == split, "study_uid"].iloc[0]


def test_validation_has_no_note():
    assert live.origin_of(first("val")) == ("val", "")


def test_train_note():
    assert live.origin_of(first("train")) == ("train", "Model was trained on this scan, score is optimistic")


def test_outside_note():
    assert live.origin_of("1.2.3.4.not.in.the.splits") == ("outside", "Outside the studied data: score is unvalidated, not a result")


def test_sealed_sets_are_refused():
    for split in ("test", "shifted"):
        try:
            live.origin_of(first(split))
        except live.SealedStudyError:
            continue
        raise AssertionError(f"{split} study was not refused")


def test_every_split_value_is_handled():
    # A new split name in splits.csv must not slip through silently.
    for split in SPLITS.split.unique():
        assert split in L["refused_splits"] or split in L["origin_notes"], split


def test_sealed_refusal_happens_before_any_pixel_is_read(monkeypatch=None):
    # Pretend a folder's header says it is a sealed study; process() must never be called.
    calls = []
    real = (live.find_series, live.study_uid_of, live.preprocess_code)
    live.find_series = lambda folder: ("x", 1, 1)
    live.study_uid_of = lambda d: first("shifted")
    live.preprocess_code = lambda: calls.append("preprocess") or {}
    try:
        live.score_dicom_folder("anything")
        raise AssertionError("not refused")
    except live.SealedStudyError:
        assert calls == []
    finally:
        live.find_series, live.study_uid_of, live.preprocess_code = real


def test_app_shows_refusal_and_origin_notes():
    real = (live.find_series, live.study_uid_of)
    live.find_series = lambda folder: ("x", 1, 1)
    try:
        live.study_uid_of = lambda d: first("test")
        assert L["refusal"] in show_live("D:/x")
    finally:
        live.find_series, live.study_uid_of = real
    card = {"study_uid": "u", "tier": "Uncertain", "probability": 0.3, "score": 0.4, "k": 10, "t_low": 0.149, "t_high": 0.612,
            "top_slabs": [], "n_slabs_used": 1, "n_slabs_total": 1, "warnings": [], "mode_note": L["note"]}
    for split in ("train", "outside"):
        assert L["origin_notes"][split] in card_html({**card, "origin_note": L["origin_notes"][split]})
    assert "cd-origin" not in card_html({**card, "origin_note": ""})


def test_missing_folder_message():
    assert "Could not score this folder" in show_live("Z:/no/such/folder")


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
