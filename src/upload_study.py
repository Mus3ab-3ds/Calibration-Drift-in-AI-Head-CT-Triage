"""Live mode upload: score one study from a ZIP or from an uploaded folder of DICOM files.

Research prototype, adds no results. Same pipeline and same card as the path box (infer_dicom.score_dicom_folder).
Order of checks, before any pixel is read:
  (a) it must be a DICOM series: pictures (JPEG, PNG, ...) and single non-ZIP files are refused
  (b) a ZIP is unpacked safely: no "../", no absolute paths, no links, no encryption, total size under the limit
  (c) StudyInstanceUID is read from one header only (pixels skipped) and the origin check runs; sealed studies stop here
Every uploaded copy and the unzip folder are deleted in a `finally` block, whether scoring works or fails.
Nothing about the study is printed or logged.
"""
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import infer_dicom as live  # also puts .pydeps_app (pydicom) on the path
import pydicom

UP = live.D["upload"]
TMP = Path(UP["temp_dir"])
WORK = TMP / "work"            # unzip / copy folder, one sub-folder per upload
GRADIO_DIR = TMP / "gradio"    # Gradio's own upload cache (GRADIO_TEMP_DIR, set in app/app.py)
CHUNK = 1 << 20                # copy 1 MB at a time while counting the unzipped size


class UploadRefusal(ValueError):
    """An upload that is not scored. The message is shown on the card area."""


def limit_bytes():
    return UP["max_unzipped_mb"] * 1024 * 1024


def is_picture(path):
    return Path(path).suffix.lower() in UP["image_extensions"]


def header(path):
    """DICOM header only (pixels are not read), or None if the file is not DICOM."""
    try:
        with open(path, "rb") as f:
            has_preamble = f.read(132)[128:132] == b"DICM"
        ds = pydicom.dcmread(path, stop_before_pixels=True, force=True)
        if has_preamble or ("StudyInstanceUID" in ds and "SOPClassUID" in ds):
            return ds
    except Exception:
        return None
    return None


def safe_extract(zip_path, dest):
    """Unpack a ZIP into `dest`, refusing unsafe paths, links, encryption and anything over the size limit."""
    with zipfile.ZipFile(zip_path) as zf:
        infos = zf.infolist()
        if sum(i.file_size for i in infos) > limit_bytes():
            raise UploadRefusal(f"Refused: the ZIP unpacks to more than {UP['max_unzipped_mb']} MB, the limit set in config.yaml.")
        for i in infos:
            name = i.filename.replace("\\", "/")
            if name.startswith("/") or re.match(r"^[A-Za-z]:", name) or ".." in PurePosixPath(name).parts:
                raise UploadRefusal('Refused: the ZIP contains unsafe paths ("../" or absolute paths).')
            if (i.external_attr >> 16) & 0o170000 == 0o120000:
                raise UploadRefusal("Refused: the ZIP contains links. Pack the DICOM files themselves.")
            if i.flag_bits & 0x1:
                raise UploadRefusal("Refused: the ZIP is encrypted.")
        root, written = dest.resolve(), 0
        for i in infos:
            if i.is_dir():
                continue
            target = dest.joinpath(*PurePosixPath(i.filename.replace("\\", "/")).parts)
            if root not in target.resolve().parents:  # second guard against escaping the folder
                raise UploadRefusal('Refused: the ZIP contains unsafe paths ("../" or absolute paths).')
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(i) as src, open(target, "wb") as out:
                while block := src.read(CHUNK):
                    written += len(block)
                    if written > limit_bytes():  # the sizes in a ZIP can lie; count what is really written
                        raise UploadRefusal(f"Refused: the ZIP unpacks to more than {UP['max_unzipped_mb']} MB, the limit set in config.yaml.")
                    out.write(block)


def gather_folder(files, dest):
    """Uploaded folder: Gradio flattens it, so files are regrouped by SeriesInstanceUID (header only)."""
    for n, f in enumerate(files):
        ds = header(f)
        if ds is None:
            continue  # not DICOM: left out
        series = re.sub(r"[^0-9A-Za-z.]", "_", str(ds.get("SeriesInstanceUID", "series")))
        (dest / series).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, dest / series / f"{n:05d}.dcm")


def delete_upload(paths):
    """Remove Gradio's uploaded copies and their now-empty cache folders."""
    for p in paths:
        p = Path(p)
        p.unlink(missing_ok=True)
        parent = p.parent
        while parent != GRADIO_DIR and GRADIO_DIR in parent.parents:
            try:
                parent.rmdir()  # only works when empty
            except OSError:
                break
            parent = parent.parent


def score_upload(upload):
    """ZIP path (str) or list of uploaded file paths (folder) -> report card dict. Deletes every copy afterwards."""
    paths = [upload] if isinstance(upload, (str, Path)) else list(upload or [])
    WORK.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=WORK))
    study = work / "study"
    study.mkdir()
    try:
        if not paths:
            raise UploadRefusal("Choose a ZIP of one study, or a folder of DICOM files, first.")
        # (a) a DICOM series, not a picture or a single loose file
        if len(paths) == 1:
            if is_picture(paths[0]) or not zipfile.is_zipfile(paths[0]):
                raise UploadRefusal(UP["picture_message"])
            safe_extract(paths[0], study)  # (b)
        else:
            if all(is_picture(p) for p in paths):
                raise UploadRefusal(UP["picture_message"])
            gather_folder(paths, study)
        dicom = [f for f in study.rglob("*") if f.is_file() and header(f) is not None]
        for f in study.rglob("*"):
            if f.is_file() and f not in dicom:
                f.unlink()  # not DICOM: removed before scoring
        if len(dicom) < UP["min_files"]:
            raise UploadRefusal(UP["picture_message"])
        # (c) origin check from one header, pixels not read. Sealed studies are refused here.
        series_dir, _, _ = live.find_series(study)
        first = next(f for f in sorted(Path(series_dir).iterdir()) if f.is_file())
        uid = str(header(first).get("StudyInstanceUID", "")).strip()
        if not uid:
            raise UploadRefusal("No StudyInstanceUID found in this upload.")
        live.origin_of(uid)
        return live.score_dicom_folder(study)  # the same code as the path box
    except UploadRefusal:
        raise
    except live.SealedStudyError as e:
        raise UploadRefusal(str(e))
    except zipfile.BadZipFile:
        raise UploadRefusal(UP["picture_message"])
    except (FileNotFoundError, ValueError, RuntimeError) as e:
        raise UploadRefusal("Could not score this upload. " + str(e).splitlines()[0])
    finally:
        shutil.rmtree(work, ignore_errors=True)
        delete_upload(paths)
