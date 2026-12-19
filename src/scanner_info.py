"""Scanner details for the report card, read from the DICOM header. Information only.

Nothing here reaches the model, the probability or the tier. Only four fields are read (manufacturer, model name,
convolution kernel, slice thickness), pixels are never read, and nothing is printed or written to disk.
"""
import math
import os

from infer_study import D  # also puts the project packages on the path

SC = D["scanner"]
# StudyInstanceUID and SpecificCharacterSet are only used to recognise a DICOM file and decode its text.
TAGS = ["SpecificCharacterSet", "StudyInstanceUID", "Manufacturer", "ManufacturerModelName", "ConvolutionKernel", "SliceThickness"]
NAMES = {raw.casefold(): shown for raw, shown in SC["names"].items()}  # keys are the strings in data/splits.csv


def text_of(ds, keyword):
    """One header value as clean text; "" if the tag is missing, empty or unreadable. Several values are joined."""
    try:
        value = ds.get(keyword)
        if value is None:
            return ""
        parts = [value] if isinstance(value, (str, bytes)) or not hasattr(value, "__iter__") else list(value)
        parts = [p.decode("utf-8", "replace") if isinstance(p, bytes) else str(p) for p in parts]
        parts = [" ".join("".join(c if c.isprintable() else " " for c in p).split()) for p in parts]
        return ", ".join(p for p in parts if p)
    except Exception:  # a badly formed value must not stop the card
        return ""


def thickness_of(ds):
    """Slice thickness as "5 mm", or "" if it is missing or not a positive number."""
    try:
        mm = float(text_of(ds, "SliceThickness"))
    except ValueError:
        return ""
    return f"{mm:g} mm" if math.isfinite(mm) and mm > 0 else ""


def describe(ds):
    """Dataset (or None) -> {"chip": the four fields, "status": the scanner group sentence}."""
    maker = text_of(ds, "Manufacturer") if ds is not None else ""
    known = NAMES.get(maker.casefold())
    if not maker:
        status = SC["status"]["unknown"]
    elif maker.casefold() == SC["training_maker"].casefold():
        status = SC["status"]["training"]
    else:
        status = SC["status"]["not_training"]
    name = known or (f"{maker} ({SC['other']})" if maker else "")
    rest = ["", "", ""] if ds is None else [text_of(ds, "ManufacturerModelName"), text_of(ds, "ConvolutionKernel"), thickness_of(ds)]
    return {"chip": " | ".join(v or SC["missing"] for v in [name, *rest]), "status": status}


def read_series(series_dir):
    """Header of the first DICOM file (file-name order) in the series folder chosen by infer_dicom.find_series()."""
    try:
        import pydicom
        for entry in sorted(os.listdir(series_dir)):
            try:
                ds = pydicom.dcmread(os.path.join(series_dir, entry), stop_before_pixels=True, force=True, specific_tags=TAGS)
                if text_of(ds, "StudyInstanceUID"):
                    return describe(ds)
            except Exception:
                continue
    except Exception:
        pass
    return describe(None)


def demo_validation():
    """Demo studies are validation studies, and the validation split is the training maker only (tested)."""
    return {"chip": f"{SC['names'][SC['training_maker']]} | {SC['demo_word']}", "status": SC["status"]["training"],
            "label": SC["demo_label"]}
