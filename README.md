# Calibration Drift in AI Head-CT Triage (research study)

Research study, not a medical device. Start with
`PREREGISTRATION.md` and `reports/results_summary.md`.

## Quick start

1. Double-click `Start_App.bat` in this folder. Keep the black window open.
2. The browser opens http://127.0.0.1:7860 after about 20 seconds (or open it yourself).
3. Tabs: Demo mode (saved studies), Live mode (a DICOM folder or ZIP), Worklist, Queue lab, Findings (saved results as graphs).
4. On a projector the page enlarges automatically; Ctrl + / Ctrl − also zoom. Tab and Enter work everywhere.
5. To stop, close the black window. If a file is missing, the page lists it and says what to do.

## How to run the demo

The demo shows the report-card format for one study: score, calibrated probability and tier.
It is a research prototype. It adds no results and is not for patient care.

```
python app/app.py
```

Then open http://127.0.0.1:7860 in a browser. To check it first:

```
python tests/test_demo.py
```

- **Runs offline, on this laptop only.** The address `127.0.0.1` cannot be reached from another computer. Do not turn on Gradio sharing and do not upload the app, the data or the screenshots anywhere public (the Moscow data is CC-BY-NC-ND and private).
- **Demo mode tab.** The dropdown holds 4 studies from the validation split, chosen by a fixed rule in `config.yaml` (`demo.pick_groups`). They are illustrative, not results. Studies from the two sealed test sets are refused by the code.
- **One-time setup on a new laptop** (needs internet once): `python -m pip install --target .pydeps_app -r app/requirements.txt`. The analysis packages stay in `.pydeps`. Live mode also needs the ResNet50 weights file (see below).
- Other commands: `python src/infer_study.py` prints the app-vs-saved match table, `python tests/check_contrast.py` prints the colour contrast ratios, `python app/make_screenshots.py` rebuilds `results/demo_card_examples.png`.

## How to run live mode

Live mode scores one DICOM study folder that is already on this laptop. It runs the Kaggle preprocessing
and feature code unchanged, on the CPU, then the same 3 heads, Platt scaling and tier rule.

1. Start the app with `python app/app.py` and open http://127.0.0.1:7860.
2. Open the **Live mode** tab, type the path of a study folder (for example `D:/some_folder/<StudyInstanceUID>`), press **Score this folder**.
3. Wait about 10 to 20 seconds (measured 9.5 to 12 s per scan on this laptop, plus about 6 s the first time).

- **Local path only.** Nothing is uploaded; the app reads the folder from disk. No DICOM file is copied into the project; slabs go to a temporary folder that is deleted at once.
- **Which series:** the sub-folder with the most files (the project's "most slices" rule).
- **Study origin**, looked up by StudyInstanceUID in `data/splits.csv`:
  - validation: no extra note
  - train: "Model was trained on this scan, score is optimistic"
  - internal test or shifted (sealed): **refused** before any pixel is read
  - not in `splits.csv`: "Outside the studied data: score is unvalidated, not a result"
- **Live scores are close to the cached scores, not identical.** Kaggle computed ResNet50 features on a GPU in half precision; this laptop computes them on the CPU in full precision. On 3 validation studies the score differed by 0.004 to 0.020 and the probability by up to 0.003, with the same tier. See `LIVE_MODE_SUMMARY.md`.
- **Needs** `pydicom` (in `.pydeps_app`) and the torchvision ResNet50 `IMAGENET1K_V2` weights at `~/.cache/torch/hub/checkpoints/resnet50-11ad3fa6.pth`. The app never downloads them; it checks the file's hash and stops if the file is damaged.
- Check command: `python src/infer_dicom.py --check <folder holding validation study folders>` prints live vs cached results. Tests: `python tests/test_live.py`.

## How to use the worklist

The **Worklist** tab shows a small simulated reading queue. It is illustrative, not results, and shows no wait times (those come from the queue simulation).

- **Starting queue:** 10 validation studies drawn with a fixed seed (`demo.worklist` in `config.yaml`), without using the dataset label, in a seeded arrival order. Scores come from the cached features.
- **Sorted by probability** (default): highest calibrated probability first, ties broken by arrival number. Sorting uses the full value; 2 decimals are shown.
- **FIFO view:** the same rows in arrival order. The filled button and the "Active view" line show which view is on.
- **Click a row** to open its full report card under the table.
- **Add a live study:** score a study in Live mode, then press **Add scan to queue**. It gets the next arrival number and the table re-sorts at once; a message says its place in both views. Duplicates and sealed studies are refused; a train study joins with its "optimistic" note. The queue holds at most 25 studies.
- **Reset queue** restores the starting 10. The queue lives in memory for your browser session only; nothing is saved.

## How to upload a study

In **Live mode**, instead of typing a path you can upload:

- **A ZIP of one study** (left box), or
- **A folder of DICOM files** (right box; the browser asks you to pick the folder).

Then press **Score upload**. The same pipeline and the same card as the path box are used; an upload and a path give identical scores.

- Refused before any pixel is read: pictures (JPEG, PNG, BMP and others) and single loose files ("This needs a full DICOM series..."), ZIPs with `../`, absolute paths, links or encryption, ZIPs that unpack to more than 600 MB (`demo.upload.max_unzipped_mb`), and studies from the two sealed test sets.
- Uploaded files are kept only in `D:/cd_upload_tmp` (outside the project, `demo.upload.temp_dir`) and deleted as soon as scoring ends, even if it fails.
- A series with fewer slabs than the 10 the score averages gets the lines "Short series..." and "Very few slices: the score is not reliable".
- Tests: `python tests/test_worklist.py` and `python tests/test_upload.py` (the upload tests need the validation studies in `D:/cd_live_tmp`).

## The ISEF talk

- **Main deck:** open `presentation/Calibration_Drift_ISEF.html` in Edge or Chrome (works offline). Press F for full screen.
- **Keys:** right arrow / space / click = next, left arrow = back, P = presenter view (notes, timer, next slide), N = notes panel, H = help.
- **Rebuild:** `python presentation/build_html_deck.py`, then `python presentation/qa_html.py` and `python presentation/render_html.py` (previews in `presentation/preview_html/`).
- **Backups:** Ctrl+P > Save as PDF gives a static copy of every slide; `presentation/Calibration_Drift_ISEF.pptx` is the PowerPoint version.
