"""Tests for the Live mode upload (ZIP or folder). Validation studies only.

Needs the 3 extracted validation studies in D:/cd_live_tmp/studies (outside the repo); tests that need them say SKIP if missing.
Every test puts its "uploaded" files where Gradio would (temp_dir/gradio/<folder>/) and checks the temp folder is empty afterwards.
The sealed-study test builds a fake upload: a validation file whose header StudyInstanceUID is replaced by a sealed study's UID
(read from the split column of splits.csv only). No sealed image or score is read.
Run:  python tests/test_upload.py
"""
import io
import os
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import pandas as pd

import infer_dicom as live
import upload_study as up
import pydicom
from PIL import Image

STUDIES = next((p for p in (Path("D:/cd_live_tmp/studies"), Path("D:/Meow/cd_live_tmp/studies")) if p.is_dir()), Path("D:/cd_live_tmp/studies"))
UID = "1.2.643.5.1.13.13.12.2.77.8252.14051003041202050315030601001413"  # validation study, 219 slices
SPLITS = pd.read_csv(ROOT / "data/splits.csv", usecols=["study_uid", "split"])
UP = up.UP


class Skip(Exception):
    pass


def need_studies():
    if not (STUDIES / UID).is_dir():
        raise Skip("validation DICOM folder not found in D:/cd_live_tmp")


def leftover_files():
    return [p for p in up.TMP.rglob("*") if p.is_file()] if up.TMP.exists() else []


def gradio_slot():
    """A fresh folder where Gradio would keep an upload."""
    up.GRADIO_DIR.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(dir=up.GRADIO_DIR))


def make_zip(files_and_names, path, mode=zipfile.ZIP_STORED):
    with zipfile.ZipFile(path, "w", mode) as z:
        for f, name in files_and_names:
            z.write(f, name)
    return path


def series_files(uid=UID):
    series_dir, _, _ = live.find_series(STUDIES / uid)
    return sorted(Path(series_dir).iterdir())


def expect_refusal(upload, text):
    try:
        up.score_upload(upload)
    except up.UploadRefusal as e:
        assert text in str(e), str(e)
    else:
        raise AssertionError("not refused")
    assert leftover_files() == [], leftover_files()


def test_zip_and_folder_upload_match_the_path_box():
    need_studies()
    by_path = live.score_dicom_folder(STUDIES / UID)
    files = series_files()
    zip_path = make_zip([(f, f"{UID}/series/{f.name}") for f in files], gradio_slot() / "study.zip")
    by_zip = up.score_upload(str(zip_path))
    assert leftover_files() == [], leftover_files()
    folder = []
    for f in files:  # Gradio keeps each uploaded file of a folder in its own cache folder
        d = gradio_slot()
        (d / f.name).write_bytes(f.read_bytes())
        folder.append(str(d / f.name))
    by_folder = up.score_upload(folder)
    assert leftover_files() == [], leftover_files()
    rows = [("path box", by_path), ("ZIP upload", by_zip), ("folder upload", by_folder)]
    print("\n    way in          score        probability   tier       |score diff|  |prob diff|")
    for name, c in rows:
        print(f"    {name:15s} {c['score']:.9f}  {c['probability']:.9f}  {c['tier']:10s} "
              f"{abs(c['score'] - by_path['score']):.1e}      {abs(c['probability'] - by_path['probability']):.1e}")
    for _, c in rows[1:]:
        assert abs(c["score"] - by_path["score"]) <= 1e-6 and abs(c["probability"] - by_path["probability"]) <= 1e-6
        assert c["tier"] == by_path["tier"] and c["study_uid"] == UID and c["mode_note"] == live.L["note"]


def test_pictures_and_single_files_refused():
    for ext, fmt in ((".png", "PNG"), (".jpg", "JPEG"), (".bmp", "BMP")):
        p = gradio_slot() / f"scan{ext}"
        Image.new("L", (64, 64)).save(p, fmt)
        expect_refusal(str(p), UP["picture_message"])
    p = gradio_slot() / "notes.txt"
    p.write_text("not a scan")
    expect_refusal(str(p), UP["picture_message"])
    pics = []
    for i in range(3):  # a "folder" of pictures
        q = gradio_slot() / f"img{i}.png"
        Image.new("L", (8, 8)).save(q, "PNG")
        pics.append(str(q))
    expect_refusal(pics, UP["picture_message"])


def test_single_dicom_file_refused():
    need_studies()
    p = gradio_slot() / "one.dcm"
    p.write_bytes(series_files()[0].read_bytes())
    expect_refusal(str(p), UP["picture_message"])


def test_zip_with_traversal_or_absolute_path_or_link_refused():
    for bad in ("../evil.dcm", "a/../../evil.dcm", "/abs/evil.dcm", "C:/evil.dcm"):
        p = gradio_slot() / "bad.zip"
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("ok/one.dcm", b"x")
            z.writestr(bad, b"x")
        expect_refusal(str(p), "unsafe paths")
    p = gradio_slot() / "link.zip"
    with zipfile.ZipFile(p, "w") as z:
        info = zipfile.ZipInfo("ok/link.dcm")
        info.external_attr = (0o120777 << 16)  # a symbolic link entry
        z.writestr(info, "/etc/passwd")
    expect_refusal(str(p), "links")


def test_sealed_study_refused_before_pixels():
    need_studies()
    sealed = SPLITS.loc[SPLITS.split == "shifted", "study_uid"].iloc[0]
    calls = []
    real = (live.score_dicom_folder, live.preprocess_code, live.feature_code, live.study_uid_of)
    live.score_dicom_folder = lambda *a, **k: calls.append("score") or {}
    live.preprocess_code = lambda: calls.append("pixels") or {}
    live.feature_code = lambda: calls.append("resnet") or {}
    live.study_uid_of = lambda d: calls.append("full read") or ""
    try:
        buf = []
        for f in series_files()[:3]:
            ds = pydicom.dcmread(f, force=True)
            ds.StudyInstanceUID = sealed
            b = io.BytesIO()
            ds.save_as(b)
            buf.append((b.getvalue(), f.name))
        p = gradio_slot() / "sealed.zip"
        with zipfile.ZipFile(p, "w") as z:
            for data, name in buf:
                z.writestr(f"s/series/{name}", data)
        expect_refusal(str(p), live.L["refusal"])
        assert calls == [], calls
    finally:
        live.score_dicom_folder, live.preprocess_code, live.feature_code, live.study_uid_of = real


def test_oversized_zip_refused():
    need_studies()
    old = UP["max_unzipped_mb"]
    UP["max_unzipped_mb"] = 1  # small limit for the test; three slices are about 1.5 MB
    try:
        files = series_files()[:3]
        p = make_zip([(f, f"s/series/{f.name}") for f in files], gradio_slot() / "big.zip", zipfile.ZIP_DEFLATED)
        expect_refusal(str(p), "MB, the limit")
    finally:
        UP["max_unzipped_mb"] = old


def test_very_few_slices_warning():
    need_studies()
    files = series_files()
    order = sorted(files, key=lambda f: int(pydicom.dcmread(f, stop_before_pixels=True, force=True).InstanceNumber))
    mid = len(order) // 2
    few = order[mid:mid + 12]  # 12 neighbouring 1 mm slices: about 3 slabs
    p = make_zip([(f, f"s/series/{f.name}") for f in few], gradio_slot() / "few.zip")
    card = up.score_upload(str(p))
    assert leftover_files() == []
    assert "Very few slices: the score is not reliable" in card["warnings"], card["warnings"]
    assert any(w.startswith("Short series") for w in card["warnings"])
    assert any(w.startswith("Thin series") for w in card["warnings"])


def test_temp_folder_is_outside_the_repo():
    assert ROOT not in up.TMP.resolve().parents and up.TMP.resolve() != ROOT
    from app import UPLOAD_TMP  # app/app.py sets GRADIO_TEMP_DIR to this folder before importing gradio
    assert os.environ["GRADIO_TEMP_DIR"] == str(UPLOAD_TMP / "gradio")
    assert leftover_files() == []


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "app"))
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("PASS", name)
            except Skip as e:
                print("SKIP", name, e)
            except Exception as e:  # show the real failure, keep going
                failed += 1
                print("FAIL", name, repr(e)[:300])
    sys.exit(1 if failed else 0)
