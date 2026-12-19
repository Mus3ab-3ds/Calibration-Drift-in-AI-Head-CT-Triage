"""Tests for the scanner chip. In-memory DICOM datasets and data/splits.csv (split and maker columns only).

No scan is read and no sealed file is opened.
Run:  python tests/test_scanner_info.py
"""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "app"), str(ROOT / ".pydeps")]

import pandas as pd

import infer_dicom as live  # also puts .pydeps_app (pydicom) on the path
import scanner_info as si
from app import card_html, show
from infer_study import pick_demo_studies
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian

SC = si.SC
TRAIN, OTHER, UNKNOWN = (SC["status"][k] for k in ("training", "not_training", "unknown"))
SECRET = "SECRET"


def make(**values):
    ds = Dataset()
    ds.StudyInstanceUID = "1.2.3"
    for key, value in values.items():
        setattr(ds, key, value)
    return ds


def full(maker):
    return make(Manufacturer=maker, ManufacturerModelName="Model X", ConvolutionKernel="FC21", SliceThickness="5.0")


def test_each_maker():
    for raw, name, status in (("TOSHIBA", "Toshiba", TRAIN), ("toshiba", "Toshiba", TRAIN), ("GE MEDICAL SYSTEMS", "GE", OTHER),
                              ("SIEMENS", "Siemens", OTHER), ("Philips", "Philips", OTHER), ("PHILIPS ", "Philips", OTHER)):
        got = si.describe(full(raw))
        assert got == {"chip": f"{name} | Model X | FC21 | 5 mm", "status": status}, (raw, got)


def test_unknown_maker_stays_as_read():
    got = si.describe(full("Acme Imaging"))
    assert got["chip"].startswith("Acme Imaging (other) | ") and got["status"] == OTHER, got


def test_missing_and_empty_maker_are_unknown():
    for ds in (make(SliceThickness="1"), full(""), full("   ")):
        got = si.describe(ds)
        assert got["status"] == UNKNOWN and got["chip"].startswith("not recorded | "), got


def test_multi_valued_kernel():
    ds = full("SIEMENS")
    ds.ConvolutionKernel = ["Hr40", "3"]
    assert " | Hr40, 3 | " in si.describe(ds)["chip"]


def test_slice_thickness_missing_text_or_nonsense():
    assert si.describe(make(Manufacturer="TOSHIBA"))["chip"] == "Toshiba | not recorded | not recorded | not recorded"
    for bad in ("thick", "", "-1", "0", "nan"):
        ds = make(Manufacturer="TOSHIBA")
        ds.add_new(0x00180050, "LO", bad)  # stored as text
        assert si.describe(ds)["chip"].endswith("| not recorded"), bad


def test_non_ascii_text_and_html_escaping():
    ds = full("Тошиба")
    ds.SpecificCharacterSet = "ISO_IR 192"
    ds.ManufacturerModelName = "Modèle <b>"
    got = si.describe(ds)
    assert "Тошиба (other)" in got["chip"] and "Modèle <b>" in got["chip"]
    html = card_html({**CARD, "scanner": got})
    assert "Modèle &lt;b&gt;" in html and "Modèle <b>" not in html


CARD = {"study_uid": "u", "tier": "Uncertain", "probability": 0.3, "score": 0.4, "k": 10, "t_low": 0.149, "t_high": 0.612,
        "top_slabs": [], "n_slabs_used": 1, "n_slabs_total": 1, "warnings": [], "mode_note": live.L["note"]}


def write(folder, name, ds):
    ds.file_meta = FileMetaDataset()
    ds.file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    ds.file_meta.MediaStorageSOPClassUID = "1.2.840.10008.5.1.4.1.1.2"
    ds.file_meta.MediaStorageSOPInstanceUID = "1.2.3.4"
    ds.save_as(Path(folder) / name, enforce_file_format=True)


def test_series_folder_shows_the_four_fields_only():
    with tempfile.TemporaryDirectory() as tmp:
        ds = full("GE MEDICAL SYSTEMS")
        ds.PatientName = ds.PatientID = ds.InstitutionName = ds.StationName = ds.DeviceSerialNumber = SECRET
        ds.StudyDate = "19990101"
        (Path(tmp) / "0_readme.txt").write_text("not a scan")
        write(tmp, "1.dcm", ds)
        got = si.read_series(tmp)
        assert got == {"chip": "GE | Model X | FC21 | 5 mm", "status": OTHER}, got
        assert SECRET not in str(got) and "1999" not in str(got)


def test_unreadable_folder_does_not_crash():
    with tempfile.TemporaryDirectory() as tmp:
        for folder in (tmp, str(Path(tmp) / "nowhere")):
            assert si.read_series(folder)["status"] == UNKNOWN


def test_names_and_training_maker_match_splits():
    s = pd.read_csv(ROOT / "data/splits.csv", usecols=["split", "maker"])
    assert set(s.maker) == set(SC["names"])
    assert set(s.loc[s.split.isin(["train", "val"]), "maker"]) == {SC["training_maker"]}


def test_demo_cards_show_the_split_maker():
    for uid in pick_demo_studies():
        html = show(uid)
        assert "Toshiba | validation study" in html and TRAIN in html and SC["demo_label"] in html


def test_card_without_scanner_is_unchanged_and_wording():
    assert "cd-chip\">" not in card_html(CARD)
    words = " ".join([SC["label"], SC["demo_label"], *SC["status"].values()]).lower()
    for banned in ("detect", "diagnos", "clinical", "handles", "reliab", "accura", "correct"):
        assert banned not in words, banned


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
