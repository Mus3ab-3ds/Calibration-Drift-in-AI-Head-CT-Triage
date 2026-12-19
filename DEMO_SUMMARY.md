# Demo app summary (report card)

> Update: live mode and the banner removal are described in [LIVE_MODE_SUMMARY.md](LIVE_MODE_SUMMARY.md).

Written 2026-11-10. Research prototype to show the output format at the exhibition.
**It adds no results.** No model, recipe, calibration, cutoff, preregistration or sealed number was changed.

## 1. Open the app

| What | Where |
|---|---|
| Start the app | `python app/app.py` |
| App address (this laptop only) | http://127.0.0.1:7860 |
| Check everything first | `python tests/test_demo.py` |
| Example cards (picture) | [results/demo_card_examples.png](results/demo_card_examples.png) |

The app runs offline. `127.0.0.1` cannot be reached from another computer. Do not turn on Gradio sharing.

![Three example cards, illustrative, not results](results/demo_card_examples.png)

## 2. Files made for the demo

| File | What it does |
|---|---|
| [src/infer_study.py](src/infer_study.py) | Scores one study. Imports the existing recipe code; re-implements nothing |
| [app/app.py](app/app.py) | The Gradio app and the card layout |
| [app/make_screenshots.py](app/make_screenshots.py) | Rebuilds the example-cards picture with headless Edge |
| [app/requirements.txt](app/requirements.txt) | Gradio 6.31.0 (installed in `.pydeps_app`) |
| [tests/test_demo.py](tests/test_demo.py) | 8 tests: tier boundaries, match check, sealed-set refusal, wording, contrast |
| [tests/check_contrast.py](tests/check_contrast.py) | Prints the contrast ratio of every text colour |
| [results/demo_match_check.csv](results/demo_match_check.csv) | App value vs saved value for the 4 demo studies |
| [results/demo_card_examples.png](results/demo_card_examples.png) | One card per tier, labelled "illustrative, not results" |
| [README.md](README.md) | "How to run the demo" |

## 3. Files changed

| File | Change |
|---|---|
| [config.yaml](config.yaml) | New `demo:` section only (sentences, colours, pick rule, port). Nothing else touched |
| [reports/decision_log.md](reports/decision_log.md) | 7 decisions and 1 incident dated 2026-11-10 |
| [reports/poster_numbers.csv](reports/poster_numbers.csv) | 4 rows, the demo studies' own numbers only |
| `.gitignore` | Added `.pydeps_app/` |

## 4. Existing files the app reads (not changed)

| File | Used for |
|---|---|
| [outputs/recipe.json](outputs/recipe.json) | k = 10, tissue threshold 0.01, max 48 slabs, seeds 0/1/2 |
| [outputs/platt.json](outputs/platt.json) | Platt scale 0.9637 and bias -1.2092 |
| `outputs/head_seed0.pt`, `head_seed1.pt`, `head_seed2.pt` | The 3 trained heads |
| `outputs/logits_val_seed0.csv`, `1`, `2` | Saved validation logits: cutoffs and the match check |
| `data/features/` | Cached ResNet50 features, validation studies only |
| [data/splits.csv](data/splits.csv) | Which studies are in the validation split |
| `data/full_run/preprocess_log.csv` | Slice thickness, for the "thin series" warning |
| [src/train_head.py](src/train_head.py) | `select_slabs`, `TopKHead` |
| [src/metrics.py](src/metrics.py) | `apply_platt` |
| [src/simulate_h3.py](src/simulate_h3.py) | `cutoffs`, `tiers` |

Project background: [PREREGISTRATION.md](PREREGISTRATION.md).

## 5. How one card is computed

1. Load the study's cached slab features. Drop slabs with tissue below 0.01, cap at 48 evenly spaced.
2. Each of the 3 heads scores every slab. Its study score is the mean of its top 10 slab scores.
3. **Score** = mean of the 3 heads' study scores (averaged logit).
4. **Probability** = sigmoid(0.9637 x score - 1.2092), the saved Platt scaling.
5. **Tier**: Urgent if probability >= 0.61200, Routine if < 0.14878, otherwise Uncertain. The cutoffs are derived at run time from the validation logits by the same function as the H3 analysis.

## 6. Verification

**Match check, tolerance 0.0001.** All 79 validation studies match. Largest score difference 6.0e-08, largest probability difference 7.6e-09.

| Demo study | App score | Saved score | App probability | Saved probability | Tier | Dataset label |
|---|---|---|---|---|---|---|
| A (...06090015) | 2.634449 | 2.634449 | 0.790779 | 0.790779 | Urgent | hemorrhage |
| B (...01131504) | 1.040968 | 1.040968 | 0.448671 | 0.448671 | Uncertain | hemorrhage |
| C (...00120714) | 0.430272 | 0.430272 | 0.311186 | 0.311186 | Uncertain | normal |
| D (...01001413) | -1.213668 | -1.213668 | 0.084797 | 0.084797 | Routine | normal |

"Saved" = mean of the 3 saved validation seed logits, then `platt.json`. No ensemble validation file exists in `outputs/`.
The demo studies were picked by a fixed rule: the median-probability validation study in each tier and label group.

**Tier rule on the boundaries**

| Probability | Tier |
|---|---|
| Just below 0.14878 | Routine |
| Exactly 0.14878 | Uncertain |
| Just below 0.61200 | Uncertain |
| Exactly 0.61200 | Urgent |
| 0.149 (as printed on the poster) | Uncertain |
| 0.612 (as printed on the poster) | Urgent |

**Contrast ratios (required: 4.5:1)**

| Text | Colours | Ratio |
|---|---|---|
| Body text on card | #0F1B2D on #FFFFFF | 17.28 |
| Body text on page | #0F1B2D on #F6F8FB | 16.25 |
| Secondary text on card | #475467 on #FFFFFF | 7.69 |
| Secondary text on page | #475467 on #F6F8FB | 7.23 |
| Accent text on card | #1D4ED8 on #FFFFFF | 6.70 |
| Banner text on banner | #7A4A00 on #FFF4D6 | 6.83 |
| Warning text on card | #7A4A00 on #FFFFFF | 7.48 |
| Urgent on its tier block | #B42318 on #FEF3F2 | 6.05 |
| Urgent bar label on card | #B42318 on #FFFFFF | 6.57 |
| Uncertain on its tier block | #B54708 on #FFFAEB | 5.20 |
| Uncertain bar label on card | #B54708 on #FFFFFF | 5.43 |
| Routine on its tier block | #067647 on #ECFDF3 | 5.40 |
| Routine bar label on card | #067647 on #FFFFFF | 5.69 |

**Other checks**
- All 8 tests in `tests/test_demo.py` pass.
- In the browser, every request the page made went to localhost.
- The code refuses any study outside the validation split (tested with one train, one internal-test and one shifted study ID; only the split column was read).

## 7. Not done, and differences from the request

- **Live mode** was added later the same day: see [LIVE_MODE_SUMMARY.md](LIVE_MODE_SUMMARY.md).
- **pytest is not installed.** The tests run with plain Python.
- **Banner:** removed from the app and the card pictures at the user's request (2026-11-10). `demo.show_banner: true` in `config.yaml` brings it back.
- **The picture** is drawn from the same card code and styles as the app, photographed with headless Edge. It is not a capture of the Gradio page.
- **Slab score** on the card is the mean of the 3 heads' slab scores. This is a display choice; the study score follows the saved recipe.
- **Incident, logged:** while listing `outputs/` at the start, a command printed 4 rows of the two sealed score files. Nothing was used from them.

## 8. Rules to keep

- The Moscow data is CC-BY-NC-ND and private. Do not upload the app, features, data or the picture anywhere public.
- The cards show the dataset's full study ID. Check with your teacher before putting the picture on the poster.
- The card says "score", "probability" and "tier" only. It is not a diagnosis and not a medical device.

## 9. What to say to a judge

1. "This card shows the output format only: a score, a calibrated probability and a tier. It is not a result and not a medical device."
2. "The probability comes from Platt scaling fitted on validation data, and the two cutoffs were fixed on validation data before use."
3. "The demo uses four validation studies chosen by a fixed rule. The sealed test sets are never read by the app."
