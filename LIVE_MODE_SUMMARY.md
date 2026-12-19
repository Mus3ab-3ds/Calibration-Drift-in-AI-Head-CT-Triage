# Live mode summary

Written 2026-11-10. Live mode lets the demo app score one DICOM study folder on this laptop.
It is a research prototype. **It adds no results.** No model, recipe, calibration, cutoff, preregistration or sealed number was changed, and nothing was added to `reports/poster_numbers.csv`.
The earlier demo-mode work is in [DEMO_SUMMARY.md](DEMO_SUMMARY.md).

## 1. Run it

| What | How |
|---|---|
| Start the app | `python app/app.py` |
| Open it (this laptop only) | http://127.0.0.1:7860, then the **Live mode** tab |
| Score a study | Type a local folder path, press **Score this folder** |
| Live vs cached check | `python src/infer_dicom.py --check <folder holding validation study folders>` |
| Tests | `python tests/test_demo.py` and `python tests/test_live.py` |
| Live card picture | [results/live_card_example.png](results/live_card_example.png) |

![Live mode card, illustrative, not results](results/live_card_example.png)

## 2. What was installed or downloaded (approved by you)

| Item | Details |
|---|---|
| ResNet50 weights | torchvision `IMAGENET1K_V2`, file `resnet50-11ad3fa6.pth`, 102,540,417 bytes, from download.pytorch.org. SHA-256 `11ad3fa62ca79e40addfd354a8ec4b7c75143b3038b8d2a807fbc68deab379ca`. Replaced the broken 20 MB file in `~/.cache/torch/hub/checkpoints/` |
| pydicom | 3.0.2, installed into `.pydeps_app` (kept apart from the analysis packages in `.pydeps`) |

**Which weights Kaggle used** (`notebooks/04_features.py`): `resnet50(weights=ResNet50_Weights.IMAGENET1K_V2)` with the last layer replaced by identity (2048 features). Each slab image is divided by 255, copied to 3 channels and normalised with mean (0.485, 0.456, 0.406) and std (0.229, 0.224, 0.225). On the GPU it ran in mixed precision, and features were saved as 16-bit floats.

## 3. Files

| File | New or changed | What |
|---|---|---|
| [src/infer_dicom.py](src/infer_dicom.py) | New | Live pipeline: folder, series, origin check, notebook preprocessing, ResNet50, then the existing scoring |
| [app/app.py](app/app.py) | Changed | "Demo mode" and "Live mode" tabs, origin note on the card, banner switch |
| [app/make_live_screenshot.py](app/make_live_screenshot.py) | New | Makes `results/live_card_example.png` |
| [tests/test_live.py](tests/test_live.py) | New | 8 tests: origin notes, sealed refusal, refusal before pixels, app messages |
| [tests/test_demo.py](tests/test_demo.py) | Changed | Banner check follows the config switch |
| [results/live_match_check.csv](results/live_match_check.csv) | New | Live vs cached table (below) |
| [results/live_card_example.png](results/live_card_example.png) | New | One live card, labelled "illustrative, not results" |
| [results/demo_card_examples.png](results/demo_card_examples.png) | Rebuilt | Same 3 demo cards, now without the banner |
| [config.yaml](config.yaml) | Changed | `demo.live` section, `demo.show_banner: false` |
| [app/requirements.txt](app/requirements.txt) | Changed | Added pydicom and the weights file note |
| [README.md](README.md) | Changed | New section "How to run live mode" |
| [reports/decision_log.md](reports/decision_log.md) | Changed | 6 rows dated 2026-11-10 for live mode and the banner |
| [src/infer_study.py](src/infer_study.py) | Changed | Comment only (live mode now exists) |
| [DEMO_SUMMARY.md](DEMO_SUMMARY.md) | Changed | Points here; banner and live-mode lines updated |

## 4. How live mode works (code reused, not rewritten)

1. **Series:** the sub-folder with the most files (the "most slices" rule).
2. **Origin check:** reads StudyInstanceUID from one header and looks it up in `data/splits.csv`. Sealed studies stop here, **before any pixel is read**.
3. **Preprocessing:** `read_one()` and `process()` are loaded from `notebooks/03_preprocess_all.py` and run unchanged: HU conversion, scouts and non-axial slices dropped, slices thinner than 2.5 mm averaged into about 5 mm slabs, brain window 40/80, resize to 224x224, tissue share per slab. The notebook's constants are checked against `config.yaml` at start.
4. **Features:** `features()`, `MEAN` and `STD` are loaded from `notebooks/04_features.py` and run unchanged, with the IMAGENET1K_V2 weights loaded from the local file only (the app never downloads). Features are stored as 16-bit floats, as on Kaggle.
5. **Scoring:** `infer_study.score_features()`, the same function as demo mode. Tissue below 0.01 dropped, cap 48 evenly spaced, 3 heads, top-10 mean, seed logits averaged, Platt from `outputs/platt.json`, tiers from `simulate_h3.cutoffs()` and `tiers()`.
6. **No DICOM is copied.** Slabs are written to a temporary folder that is deleted straight away.

Why the notebooks are loaded instead of imported: they are Kaggle scripts that start scanning `/kaggle/input` when run. `infer_dicom.py` reads their source and runs only the named functions and constants.

## 5. Study origin on the card

| Where the StudyInstanceUID is in `data/splits.csv` | Card shows |
|---|---|
| validation | No extra note |
| train | "Model was trained on this scan, score is optimistic" |
| internal test or shifted (sealed) | **Refused:** "Refused: this study belongs to a sealed test set. Sealed studies are never scored by this app." |
| not listed | "Outside the studied data: score is unvalidated, not a result" |

Every live card also carries the tag "Live run, illustrative, not a result".

## 6. Verification

**Live vs cached, 3 validation studies, tolerance 0.0001: NOT matched**

| Study | Live score | Cached score | Score diff | Live probability | Cached probability | Probability diff | Live tier | Cached tier |
|---|---|---|---|---|---|---|---|---|
| ...06090015 | 2.654337 | 2.634449 | 0.019887 | 0.793932 | 0.790779 | 0.003153 | Urgent | Urgent |
| ...11151111 | 0.405698 | 0.401463 | 0.004235 | 0.306132 | 0.305266 | 0.000866 | Uncertain | Uncertain |
| ...01001413 | -1.217602 | -1.213668 | 0.003935 | 0.084504 | 0.084797 | 0.000294 | Routine | Routine |

All 3 tiers agree, and the probabilities agree to 2 decimals (the precision shown on the card). The raw differences are above the 1e-4 tolerance. Nothing was adjusted to force a match.

**Diagnosis, stage by stage**

| Stage | Live vs cached |
|---|---|
| Slabs (preprocessing) | Same slab count, z-positions and tissue values. Images: 0, 3 and 3 pixels differ, each by 1 grey level out of 255 |
| ResNet50 features | Differ by up to 0.042 to 0.058 (features range 0 to about 7) |
| Score | Differs by 0.004 to 0.020 |

Test that isolates the cause: feed the **identical cached Kaggle slab images** into ResNet50 on this CPU.

| Study | CPU float32 (what live mode does) | CPU float16 emulation (diagnostic only) |
|---|---|---|
| ...11151111 | features up to 0.056 apart, score diff 0.0042 | features up to 0.007 apart, score diff 0.0045 |
| ...06090015 | features up to 0.042 apart, score diff 0.0206 | features up to 0.007 apart, score diff 0.0016 |

With identical images the gap is the same, so preprocessing is not the cause. **The cause is ResNet50 arithmetic precision.** Kaggle ran it on a GPU in half precision; the same notebook code runs in full precision on a CPU (its `autocast` is switched on only for CUDA). Emulating half precision on the CPU brings the features about 8 times closer but still not exact, because GPU and CPU do the arithmetic differently. Live mode keeps the notebook code as written.

What this means: a live score on this laptop can differ from the project's saved score by a few hundredths. A study very close to a cutoff (0.149 or 0.612) could land in a different tier live than in the saved results. None of the 3 test studies were near a cutoff.

**Top-3 slabs:** for ...01001413 the live card lists slabs 1, 15, 14; the demo card (cached features) lists 1, 15, 0. The third-ranked slab changes because its slab scores are close (-0.95 vs -0.96), and the small feature differences reorder them.

**Tests (all pass)**

| Suite | Result |
|---|---|
| `tests/test_demo.py` | 8 of 8 pass (tier boundaries, 79-study cached match, demo picks, sealed refusal, wording, contrast) |
| `tests/test_live.py` | 8 of 8 pass (validation, train and outside notes, test and shifted refused, every split value handled, refusal before any pixel is read, app messages, missing folder) |
| `tests/check_contrast.py` | Lowest ratio 5.20:1 (required 4.5:1) |
| `src/test_train_head.py` (old smoke test) | Passes. It writes to a temporary folder; `outputs/recipe.json`, `platt.json` and the 3 heads keep their 2026-11-09 timestamps |

**In the browser:** the Live mode tab scored ...01001413 from its folder and showed Routine, probability 0.08, score -1.22, with the "Live run" tag. After the restart the page has no banner.

## 7. Time per scan (this laptop)

CPU: Intel Core i5-7440HQ, 2.80 GHz, 4 logical CPUs.

| Study | Slices read | Slabs | DICOM to slabs | ResNet50 | Total |
|---|---|---|---|---|---|
| ...06090015 | 226 | 37 | 2.1 s | 7.4 s | 9.5 s |
| ...11151111 | 307 | 49 | 3.0 s | 8.9 s | 12.0 s |
| ...01001413 | 219 | 35 | 2.2 s | 7.2 s | 9.5 s |

Add about 6 s once, the first time after the app starts (loading the weights and checking their hash). Other runs measured 13.8 to 13.9 s for the same study while the laptop was busy. **About 10 to 14 seconds per scan.** The heads, Platt scaling and tier take under 0.1 s.

## 8. Test data and privacy

- The 3 test studies were extracted from `D:\MosMedData-CT-HEMORRHAGE-type VIII.zip` (read only, not changed) into **`D:\cd_live_tmp`** (380 MB, 752 files), outside the project.
- **That folder still exists.** My delete was blocked by a built-in safety check, so you need to delete it yourself (command at the end).
- The project folder contains 0 DICOM files.
- The app reads a typed local path; it has no upload box. Gradio sharing is off, and the server listens on `127.0.0.1` only.
- The Moscow data is CC-BY-NC-ND and private. Do not put the app, data, features or card pictures anywhere public. The cards show the full study ID: check with your teacher before putting a picture on the poster.

## 9. Banner removed (your instruction)

The warning banner ("Research prototype. Not a medical device. Not for patient care. A high score does not prove a bleed.") is gone from the app page and from both card pictures. It was a required item in the original demo spec, so this is logged as your decision. Each card still carries "illustrative, not a result", and the "How to read this" box is unchanged. To bring it back, set `show_banner: true` under `demo:` in `config.yaml`.

## 10. What to say to a judge

1. "Live mode runs the exact preprocessing and feature code from my Kaggle notebooks on this laptop's CPU, then the same saved heads, calibration and cutoffs."
2. "Live scores differ from my saved scores by a few hundredths, because Kaggle's GPU used half-precision arithmetic. I traced it to that step and did not adjust anything; the tiers matched on all three test studies."
3. "Studies from my two sealed test sets are refused before any image is read, and scans the model was trained on are marked as optimistic."
