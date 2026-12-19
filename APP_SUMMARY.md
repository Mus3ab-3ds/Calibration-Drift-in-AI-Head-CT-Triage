# Report-card app: full summary

Last updated 2026-11-11 (worklist, upload and poster restyle added). This file covers everything done for the local report-card app: demo mode, live mode, worklist, upload, look, verification, files and open items. Step-by-step detail is in [DEMO_SUMMARY.md](DEMO_SUMMARY.md) and [LIVE_MODE_SUMMARY.md](LIVE_MODE_SUMMARY.md).

**What the app is:** a research prototype that shows the output format for one head-CT study: a score, a calibrated probability and a tier. **It adds no results.** No model, recipe, calibration, cutoff, preregistration or sealed number was changed.

---

## 0a. Added on 2026-12-19: scanner chip

The Live mode card shows what the DICOM header says about the scanner. The user never picks it. **Information only:** the score, probability, cutoffs and tier are unchanged (identical before and after on the 3 live validation studies).

| Part | Content |
|---|---|
| Chip | Manufacturer, model name, convolution kernel, slice thickness (header value). A missing item shows "not recorded" |
| Status line | "Training scanner group" (Toshiba), "Not in the training data" (any other named maker), "Scanner group unknown" (no manufacturer) |
| Demo card | "Toshiba | validation study", from `data/splits.csv` |
| Never shown or stored | Serial number, institution, station, patient fields, dates, or any other tag. Header values are not printed or written to files by the app |

Manufacturer text is matched, ignoring case, to the strings in `data/splits.csv` (TOSHIBA, GE MEDICAL SYSTEMS, SIEMENS, Philips). Any other spelling stays as read, is marked "(other)" and counts as not in the training data. A worklist row added from Live mode opens the same card, so it shows the chip too.

Code: [src/scanner_info.py](src/scanner_info.py) (header read, same series folder as scoring), [src/infer_dicom.py](src/infer_dicom.py), [app/app.py](app/app.py), sentences under `demo.scanner` in `config.yaml`, tests in [tests/test_scanner_info.py](tests/test_scanner_info.py).

Tests on 2026-12-19: 74 of 74 (demo 12, worklist 11, upload 8, live 8, polish 10, charts 6, queue lab 8, scanner 11). Before the change: 63 of 63. The upload tests were run against an empty temp folder, because 8 old empty files in `D:/cd_upload_tmp/gradio` make them fail.

**Checked in the app (2026-12-19):** the three validation ZIPs uploaded through Live mode showed "Toshiba | Aquilion Prime SP | FC23 or FC26 | 1 mm" and "Training scanner group", with the tiers Urgent, Routine and Uncertain. Pictures: [Toshiba](results/scanner_chip_toshiba.png), [synthetic GE header](results/scanner_chip_synthetic_ge.png), [missing manufacturer](results/scanner_chip_missing_maker.png). The thickness is the header's slice thickness, not the 5 mm slab the model sees. Each upload leaves one empty file in `D:/cd_upload_tmp/gradio`.

**Limitation:** the chip shows the scanner, but the app cannot say how reliable the score is for that scanner.

---

## 0. Added on 2026-11-11

### Look: poster design system
Colours, fonts, shapes and layout follow [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md): teal panels with gradient title bars, Outfit Bold from the local file `app/assets/fonts/Outfit-Bold.ttf` (OFL licence beside it), Routine blue, Uncertain amber with dark text, Urgent red, footer strip. Every colour, font and size is a token under `design:` in `config.yaml`; a test checks no hex colour is typed in the app code. Inter is not installed, so body text uses Segoe UI. Panel-title text stays in the middle 60% of the title bar, because white on the light end of the gradient is only 4.01:1.

### Worklist tab
![Worklist in both views](results/worklist_example.png)

- Starting queue: 10 validation studies, seeded random sample (seed 42), seeded arrival order, cached scores, label never read. Mix: 4 Urgent, 2 Uncertain, 4 Routine. Labelled "Simulated arrivals, illustrative, not results".
- Columns: arrival number, short study ID (full ID on hover), tier mark (word + shape + colour), probability (2 decimals), source ("cached validation" or "live"), plus the origin note under the ID when there is one.
- **Sorted by probability** (default, highest first, ties by arrival, full value) and **FIFO view** (arrival order). The active view's button is filled and an "Active view" line names it. Cutoffs 0.149 and 0.612 are shown from `simulate_h3.cutoffs()`.
- Click a row to open its full card. **Add scan to queue** (Live mode) adds the last live result and re-sorts at once. Sealed studies and duplicates are refused; train studies join with their note; cap 25; **Reset queue** restores the start. Session memory only; no wait times.
- **Browser test:** ...06090015 was scored from its folder (live probability 0.794) and added. It became arrival 11 and landed **4th of 11** in the sorted view, just below the three studies at 0.803, 0.802 and 0.798, and last in the FIFO view. Clicking its row opened its full card.

### Upload in Live mode
- Two boxes: a single **ZIP** of one study, or a **folder** of DICOM files (both work in Gradio 6.31.0). Then **Score upload**. The path box stays.
- Checks before any pixel is read: pictures and single loose files refused ("This needs a full DICOM series (a folder or ZIP of one study), not a picture."); ZIPs with `../`, absolute paths, links or encryption refused; more than 600 MB unzipped refused; StudyInstanceUID read from one header only, then the origin check, so sealed studies are refused.
- Uploads live in `D:/cd_upload_tmp` (outside the project) and are deleted in a `finally` block whether scoring works or fails. Nothing about the study is printed.
- Same pipeline as the path box. Measured on validation study ...01001413:

| Way in | Score | Probability | Tier | Difference from path box |
|---|---|---|---|---|
| Path box | -1.217602372 | 0.084503552 | Routine | - |
| ZIP upload | -1.217602372 | 0.084503552 | Routine | 0.0 |
| Folder upload | -1.217602372 | 0.084503552 | Routine | 0.0 |

- A series with fewer slabs than the 10 the score averages adds "Short series..." and "Very few slices: the score is not reliable" (tested with a 12-slice ZIP).

---

## 1. Run it

| What | Command or address |
|---|---|
| Start the app | `python app/app.py` |
| Open it (this laptop only) | http://127.0.0.1:7860 |
| Run all checks | `python tests/test_demo.py` then `python tests/test_live.py` |
| Demo match table (79 studies) | `python src/infer_study.py` |
| Live vs cached check | `python src/infer_dicom.py --check <folder holding validation study folders>` |
| Contrast ratios | `python tests/check_contrast.py` |
| Rebuild card pictures | `python app/make_screenshots.py` and `python app/make_live_screenshot.py <study folder>` |

The app has two tabs:
- **Demo mode:** a dropdown of 4 saved validation studies. Instant and fully offline.
- **Live mode:** type the path of a DICOM study folder on this laptop, press **Score this folder**, wait about 10 to 14 seconds.

**One-time setup on a new laptop** (needs internet once): `python -m pip install --target .pydeps_app -r app/requirements.txt`, plus the ResNet50 weights file (section 7).

---

## 2. Pictures

Demo cards, one per tier (illustrative, not results): [results/demo_card_examples.png](results/demo_card_examples.png)

![Demo cards](results/demo_card_examples.png)

Live mode card, scored from a DICOM folder on this CPU (illustrative, not results): [results/live_card_example.png](results/live_card_example.png)

![Live card](results/live_card_example.png)

---

## 3. What a card shows

| Field | Content |
|---|---|
| Study ID | Full StudyInstanceUID |
| Mode tag | "Demo, illustrative, not a result" or "Live run, illustrative, not a result" |
| Origin note (live only) | See section 5 |
| Tier | Word + shape + colour: ▲ Urgent "Urgent: read first", ◆ Uncertain "Uncertain: normal queue order", ● Routine "Routine: can wait" |
| Calibrated probability | 2 decimals |
| Score | Averaged logit, 2 decimals |
| Top 3 slabs | Slab index, z-position (mm), slab score |
| Slabs used | Plus warnings: thin series averaged, capped at 48, nearly empty slabs dropped |
| Bar | The probability against the cutoffs 0.149 and 0.612 |
| "How to read this" | Collapsed box: what score, probability, tier and top slabs mean; cutoffs came from validation data |

The card never says "bleed detected" or "no bleed", never shows the dataset label, and has no Grad-CAM or heatmap (a test checks this).

**Disclaimer note: off (your instruction, 2026-11-11).** It was turned off on 2026-11-10, back on with the poster restyle, and off again at your request, although the task brief and DESIGN_SYSTEM.md say "always visible". Set `show_banner: true` under `demo:` in `config.yaml` to show it at the top of the page and the pictures.

---

## 4. How a card is computed

| Step | Demo mode | Live mode |
|---|---|---|
| 1. Input | Cached features in `data/features/` | DICOM folder on this laptop |
| 2. Series | (already chosen on Kaggle) | Sub-folder with the most files ("most slices" rule) |
| 3. Origin check | Validation split only | Lookup in `data/splits.csv`; sealed studies refused before any pixel is read |
| 4. Preprocessing | (done on Kaggle) | `read_one()` and `process()` loaded unchanged from `notebooks/03_preprocess_all.py`: HU, scouts and non-axial slices dropped, slices under 2.5 mm averaged into about 5 mm slabs, brain window 40/80, 224x224, tissue share |
| 5. Features | (done on Kaggle) | `features()`, `MEAN`, `STD` loaded unchanged from `notebooks/04_features.py`; ResNet50 `IMAGENET1K_V2`, 2048 per slab, stored as 16-bit floats |
| 6. Scoring | `infer_study.score_features()` | Same function |

Scoring, for both modes:
1. Drop slabs with tissue below 0.01, keep at most 48 evenly spaced (`train_head.select_slabs`).
2. Each of the 3 heads scores every slab; its study score is the mean of its top 10 (`train_head.TopKHead`, k from `outputs/recipe.json`).
3. **Score** = mean of the 3 heads' study scores.
4. **Probability** = sigmoid(0.9637 x score - 1.2092), from `outputs/platt.json` (`metrics.apply_platt`).
5. **Tier:** Urgent if p >= 0.61200, Routine if p < 0.14878, otherwise Uncertain. Cutoffs are derived at run time from the saved validation logits by `simulate_h3.cutoffs()`, the same function as the H3 analysis; the rule is `simulate_h3.tiers()`. Never typed in by hand.

Why the notebooks are loaded instead of imported: they are Kaggle scripts that start scanning `/kaggle/input` when run. `src/infer_dicom.py` reads their source and runs only the named functions and constants, and checks the notebook's constants against `config.yaml` at start.

---

## 5. Which studies can be scored

| Where the study is in `data/splits.csv` | Demo mode | Live mode |
|---|---|---|
| Validation | Yes (4 in the dropdown) | Yes, no extra note |
| Train | Refused | Yes, note: "Model was trained on this scan, score is optimistic" |
| Internal test (sealed) | Refused | **Refused** before any pixel is read |
| Shifted (sealed) | Refused | **Refused** before any pixel is read |
| Not listed | Not possible | Yes, note: "Outside the studied data: score is unvalidated, not a result" |

**Demo studies**, picked by a fixed rule (the median-probability validation study in each tier and label group), not by hand:

| Dropdown | Study | Tier | Dataset label |
|---|---|---|---|
| Study A | ...06090015 | Urgent | hemorrhage |
| Study B | ...01131504 | Uncertain | hemorrhage |
| Study C | ...00120714 | Uncertain | normal |
| Study D | ...01001413 | Routine | normal |

---

## 6. Verification

### 6.1 Demo mode vs saved values: MATCHED

All 79 validation studies match within 0.0001. Largest score difference 6.0e-08, largest probability difference 7.6e-09. "Saved" = mean of the 3 saved validation seed logits, then `platt.json`. Source: [results/demo_match_check.csv](results/demo_match_check.csv).

| Study | App score | Saved score | App probability | Saved probability | Tier |
|---|---|---|---|---|---|
| A ...06090015 | 2.634449 | 2.634449 | 0.790779 | 0.790779 | Urgent |
| B ...01131504 | 1.040968 | 1.040968 | 0.448671 | 0.448671 | Uncertain |
| C ...00120714 | 0.430272 | 0.430272 | 0.311186 | 0.311186 | Uncertain |
| D ...01001413 | -1.213668 | -1.213668 | 0.084797 | 0.084797 | Routine |

### 6.2 Live mode vs cached values: NOT matched within 0.0001 (tiers agree)

Source: [results/live_match_check.csv](results/live_match_check.csv).

| Study | Live score | Cached score | Score diff | Live probability | Cached probability | Probability diff | Tier (both) |
|---|---|---|---|---|---|---|---|
| ...06090015 | 2.654337 | 2.634449 | 0.019887 | 0.793932 | 0.790779 | 0.003153 | Urgent |
| ...11151111 | 0.405698 | 0.401463 | 0.004235 | 0.306132 | 0.305266 | 0.000866 | Uncertain |
| ...01001413 | -1.217602 | -1.213668 | 0.003935 | 0.084504 | 0.084797 | 0.000294 | Routine |

**Diagnosis, stage by stage:**

| Stage | Live vs cached |
|---|---|
| Slabs | Same count, z-positions and tissue values. 0, 3 and 3 pixels differ, each by 1 grey level out of 255 |
| ResNet50 features | Up to 0.042 to 0.058 apart (features range 0 to about 7) |
| Score | 0.004 to 0.020 apart |

**Isolating test:** the identical cached Kaggle slab images fed into ResNet50 on this CPU give the same gap (score diff 0.0042 and 0.0206). So preprocessing is not the cause. **The cause is ResNet50 arithmetic precision:** Kaggle ran it on a GPU in half precision, while the same notebook code runs in full precision on a CPU (its `autocast` is on only for CUDA). Emulating half precision on the CPU brings the features about 8 times closer, but not exact, because GPU and CPU arithmetic differ. Live mode keeps the notebook code as written; nothing was adjusted to force a match.

**What it means:** a live score on this laptop can differ from the saved score by a few hundredths. A study very close to 0.149 or 0.612 could get a different tier live. None of the 3 test studies was near a cutoff. The third-ranked slab can also change when two slab scores are close: for ...01001413 the live card lists slabs 1, 15, 14 and the demo card lists 1, 15, 0.

### 6.3 Tier rule on the boundaries

| Probability | Tier |
|---|---|
| Just below 0.14878 | Routine |
| Exactly 0.14878 | Uncertain |
| Just below 0.61200 | Uncertain |
| Exactly 0.61200 | Urgent |
| 0.149 (as printed on the poster) | Uncertain |
| 0.612 (as printed on the poster) | Urgent |

### 6.4 Contrast ratios (required 4.5:1, all pass)

| Text | Colours | Ratio |
|---|---|---|
| Body text on card | #0F1B2D on #FFFFFF | 17.28 |
| Body text on page | #0F1B2D on #F6F8FB | 16.25 |
| Secondary text on card | #475467 on #FFFFFF | 7.69 |
| Secondary text on page | #475467 on #F6F8FB | 7.23 |
| Accent text on card | #1D4ED8 on #FFFFFF | 6.70 |
| Warning and origin-note text | #7A4A00 on #FFF4D6 | 6.83 |
| Warning text on card | #7A4A00 on #FFFFFF | 7.48 |
| Urgent on its tier block | #B42318 on #FEF3F2 | 6.05 |
| Urgent bar label on card | #B42318 on #FFFFFF | 6.57 |
| Uncertain on its tier block | #B54708 on #FFFAEB | 5.20 |
| Uncertain bar label on card | #B54708 on #FFFFFF | 5.43 |
| Routine on its tier block | #067647 on #ECFDF3 | 5.40 |
| Routine bar label on card | #067647 on #FFFFFF | 5.69 |

### 6.5 Tests (re-run 2026-11-11, all pass)

| Suite | Result | What it covers |
|---|---|---|
| [tests/test_demo.py](tests/test_demo.py) | 11 of 11 | Cutoffs, tier boundaries, 79-study match, demo picks, sealed refusal, wording, contrast, disclaimer switch, no hex colour in app code, poster tier colours |
| [tests/test_worklist.py](tests/test_worklist.py) | 11 of 11 | Sort by probability with ties by arrival, FIFO order, validation-only start queue, sealed refused, train note, no label text, duplicates, cap 25, live row lands in the right place, cutoffs from simulate_h3, view labels |
| [tests/test_upload.py](tests/test_upload.py) | 8 of 8 | ZIP and folder match the path box (difference 0.0), pictures and loose files refused, "../" / absolute / link refused, sealed refused before pixels, oversized ZIP refused, very-few-slices warning, temp folder outside repo and empty |
| [tests/test_live.py](tests/test_live.py) | 8 of 8 | Validation, train and outside notes; test and shifted refused; every split value handled; refusal before any pixel is read; app messages; missing folder |
| `src/test_train_head.py` (old smoke test) | Passes | Writes only to a temporary folder; `outputs/recipe.json`, `platt.json` and the 3 heads keep their 2026-11-09 timestamps |

**In the browser:** demo mode switched between studies correctly; live mode scored ...01001413 from its folder (Routine, 0.08, -1.22). Every request the page made went to localhost.

---

## 7. Time per scan (live mode, this laptop)

CPU: Intel Core i5-7440HQ, 2.80 GHz, 4 logical CPUs.

| Study | Slices | Slabs | DICOM to slabs | ResNet50 | Total |
|---|---|---|---|---|---|
| ...06090015 | 226 | 37 | 2.1 s | 7.4 s | 9.5 s |
| ...11151111 | 307 | 49 | 3.0 s | 8.9 s | 12.0 s |
| ...01001413 | 219 | 35 | 2.2 s | 7.2 s | 9.5 s |

Plus about 6 s once, the first time after the app starts. Runs while the laptop was busy took up to 13.9 s. **About 10 to 14 seconds per scan.** Demo mode is instant.

---

## 8. What was installed or downloaded (each approved by you)

| Item | Details | Where |
|---|---|---|
| Gradio 6.31.0 | The app framework | `.pydeps_app` |
| pydicom 3.0.2 | Reads DICOM files (live mode) | `.pydeps_app` |
| ResNet50 `IMAGENET1K_V2` weights | The exact weights used on Kaggle. 102,540,417 bytes from download.pytorch.org, SHA-256 `11ad3fa62ca79e40addfd354a8ec4b7c75143b3038b8d2a807fbc68deab379ca`. Replaced a broken 20 MB partial download | `~/.cache/torch/hub/checkpoints/resnet50-11ad3fa6.pth` |

`.pydeps_app` is kept apart from the analysis packages in `.pydeps`, so the analysis environment is unchanged. The app never downloads anything: it checks the weights file's hash and stops if the file is damaged.

---

## 9. All files

### New
| File | What |
|---|---|
| [src/infer_study.py](src/infer_study.py) | Scoring from cached features (demo mode), match check, demo pick rule |
| [src/infer_dicom.py](src/infer_dicom.py) | Live pipeline: folder, series, origin check, notebook preprocessing and features, then the shared scoring |
| [app/app.py](app/app.py) | Gradio app: Demo and Live tabs, card layout, design system |
| [app/requirements.txt](app/requirements.txt) | Gradio, pydicom, weights note |
| [app/make_screenshots.py](app/make_screenshots.py) | Builds the demo card picture (headless Edge) |
| [app/make_live_screenshot.py](app/make_live_screenshot.py) | Builds the live card picture |
| [tests/test_demo.py](tests/test_demo.py) | Demo-mode tests |
| [tests/test_live.py](tests/test_live.py) | Live-mode tests |
| [tests/check_contrast.py](tests/check_contrast.py) | Contrast ratio check |
| [results/demo_match_check.csv](results/demo_match_check.csv) | App vs saved, 4 demo studies |
| [results/live_match_check.csv](results/live_match_check.csv) | Live vs cached, 3 studies |
| [results/demo_card_examples.png](results/demo_card_examples.png) | 3 demo cards |
| [results/live_card_example.png](results/live_card_example.png) | 1 live card |
| [README.md](README.md) | "How to run the demo" and "How to run live mode" |
| [DEMO_SUMMARY.md](DEMO_SUMMARY.md), [LIVE_MODE_SUMMARY.md](LIVE_MODE_SUMMARY.md) | Step-by-step summaries |
| `APP_SUMMARY.md` | This file |

### Changed
| File | Change |
|---|---|
| [config.yaml](config.yaml) | New `demo:` section only (sentences, colours, pick rule, port, live settings, `show_banner: false`). Nothing else touched |
| [reports/decision_log.md](reports/decision_log.md) | 13 decisions and 1 incident dated 2026-11-10 |
| [reports/poster_numbers.csv](reports/poster_numbers.csv) | 4 rows, the demo studies' own numbers only, source `results/demo_match_check.csv`. None for live mode |
| `.gitignore` | Added `.pydeps_app/` |

### Read, never changed
`outputs/recipe.json`, `outputs/platt.json`, `outputs/head_seed0/1/2.pt`, `outputs/logits_val_seed0/1/2.csv`, `data/features/`, `data/full_run/slabs/`, `data/full_run/preprocess_log.csv`, `data/splits.csv`, `notebooks/03_preprocess_all.py`, `notebooks/04_features.py`, `src/train_head.py`, `src/metrics.py`, `src/simulate_h3.py`, `PREREGISTRATION.md`.

---

## 10. Decisions (all logged in `reports/decision_log.md`)

| Decision | Decided by |
|---|---|
| Gradio (simpler than Streamlit for one HTML card), installed in `.pydeps_app` | User |
| Tier cutoffs read from `simulate_h3.cutoffs()` at run time, not stored as new numbers | User |
| 4 demo studies chosen by a fixed rule, validation split only | Default |
| No Grad-CAM; the label is never shown on the card | User |
| Slab score on the card = mean of the 3 heads' slab scores (display choice) | Default |
| Live mode built from the notebook code, loaded unchanged | User |
| ResNet50 V2 weights downloaded and pydicom installed | User |
| Live mode left in CPU full precision; the gap is reported, not hidden | User rule |
| Origin notes and sealed refusal in live mode | User |
| 3 test studies extracted to `D:\cd_live_tmp`, outside the repo | User |
| Disclaimer: off, on (poster restyle), off again; kept as a config switch | User |

---

## 11. Open items and caveats

1. **`D:\cd_live_tmp` still exists** (380 MB, the 3 extracted test studies). My delete was blocked by a built-in safety check. Please delete it yourself:

   ```bash
   rm -rf /d/cd_live_tmp
   ```

2. **No disclaimer on the page.** Cards still say "illustrative, not a result", but nothing says "not a medical device". Say it out loud at the exhibition, or set `show_banner: true`.
3. **Live scores differ from saved scores by a few hundredths** (section 6.2). Do not present a live score as a project result.
4. **Study IDs are shown in full** on every card. Check with your teacher before putting a card picture on the poster.
5. **Incident, logged:** at the start of the demo task, a listing command printed 4 rows of the two sealed score files. Both sets were already scored on 2026-11-09, and nothing was used from them.

## 12. Privacy and licence rules

- The app runs on `127.0.0.1` only, with Gradio sharing off and no upload box.
- The project folder contains 0 DICOM files. Live mode writes slabs to a temporary folder and deletes it at once.
- The Moscow data is CC-BY-NC-ND and private. Do not put the app, data, features or card pictures anywhere public, and do not create a public Kaggle dataset or notebook from them.

---

## 13. What to say to a judge

1. "This card shows the output format only: a score, a calibrated probability and a tier. It is not a result and not a medical device."
2. "The probability comes from Platt scaling fitted on validation data, and the two cutoffs were fixed on validation data before use."
3. "Live mode runs the exact preprocessing and feature code from my Kaggle notebooks on this laptop. Its scores differ from my saved ones by a few hundredths, because Kaggle's GPU used half-precision arithmetic. I traced it to that step and adjusted nothing."
4. "Studies from my two sealed test sets are refused before any image is read, and scans the model was trained on are marked as optimistic."
