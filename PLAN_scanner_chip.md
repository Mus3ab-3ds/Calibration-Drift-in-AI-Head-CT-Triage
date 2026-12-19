# PLAN: scanner chip on the Live mode card

Information only. Model, features, head weights, Platt values, cutoffs, tier rule, preprocessing, `outputs/` and `results/` numbers are not touched.

## Code
1. `src/scanner_info.py` (new): read Manufacturer, ManufacturerModelName, ConvolutionKernel, SliceThickness with pydicom, `stop_before_pixels=True`, from the first readable DICOM file (file-name order) of the series folder that `infer_dicom.find_series()` returns. No second series rule. The manufacturer is matched case-insensitively against the strings in `data/splits.csv` column `maker` (TOSHIBA, GE MEDICAL SYSTEMS, SIEMENS, Philips). Any other string stays as read and is marked "other".
2. `src/infer_dicom.py`: after the sealed-study check, add `card["scanner"]`. A header problem never stops scoring.
3. `app/app.py`: chip and status line inside the Study panel, only when the card carries scanner info (live cards). Reuses `cd-pill` styles. Demo mode: "Toshiba | validation study" from `data/splits.csv`, added in `show()` only.
4. `config.yaml`: sentences under `demo.scanner`.

A worklist row added from Live mode opens the same live card, so it shows the chip too. No worklist code changes.

## Status line
- Toshiba: "Training scanner group"
- Any other named maker: "Not in the training data"
- Missing or empty tag: "Scanner group unknown"

## Privacy
Only the four fields are read into the card. Nothing is written to a file or printed.

## Tests
- `tests/test_scanner_info.py`: in-memory datasets, all the makers and edge cases.
- Before and after scores on the 3 validation studies in `D:/Meow/cd_live_tmp/studies`.
- Whole suite. Before any change: 63 of 63 (demo 12, worklist 11, upload 8, live 8, polish 10, charts 6, queue lab 8). Upload tests were run against an empty scratch temp folder, because 8 old 0-byte files in `D:/cd_upload_tmp/gradio` make them fail.

## Needs your yes first
The three ZIPs in `D:/cd_live_tmp/test_files`, running the app, screenshots.
