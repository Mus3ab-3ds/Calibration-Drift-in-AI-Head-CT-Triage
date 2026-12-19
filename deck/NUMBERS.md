# NUMBERS.md: every number in the deck

Written by `deck/build/build_deck.py` from the files below. Minutes from the simulator are shown to 1 decimal, the project's rounding everywhere (see reports/poster_numbers.csv). Values in brackets are 95% confidence intervals. Numbers inside app screenshots are app output for saved validation studies (illustrative, not results).

| Slide | Number | Value shown | Source file | Location in file |
|---|---|---|---|---|
| 1 | Project code | ENBM-13 | config.yaml | deck.code (poster: CODE: ENBM-13) |
| 2 | Calibration example (definition, not a result) | 70% | reports/results_summary.md | section 'What I found', item 3: 'when the AI says 70%, is it right about 70% of the time?' |
| 3 | Slab thickness (mm) | 5 | config.yaml | preprocess.target_slab_mm (line 27) |
| 3 | Brain window centre / width (HU) | 40 / 80 | config.yaml | preprocess.window_center_hu, window_width_hu (lines 31-32) |
| 3 | Image size (px) | 224 | config.yaml | preprocess.image_size (line 33) |
| 3 | Seeds | 3 | outputs/recipe.json | seeds [0, 1, 2] |
| 3 | Top-k slabs | 10 | outputs/recipe.json | k |
| 3 | Train studies | 367 | results/audit_per_split.csv | row train, column studies |
| 3 | Validation studies | 79 | results/audit_per_split.csv | row val, column studies |
| 3 | Internal test studies | 78 | results/audit_per_split.csv | row test, column studies |
| 3 | Shifted test studies | 175 | results/audit_per_split.csv | row shifted, column studies |
| 3 | Total studies | 699 | results/audit_per_split.csv | sum of column studies (367+79+78+175) |
| 3 | Bleed share internal test / shifted (%) | 39.7 / 59.4 | results/audit_per_split.csv | rows test, shifted; column prevalence_pct |
| 4 | Demo card A score / probability / tier (illustrative, not results) | 2.63 / 0.79 / Urgent | results/demo_match_check.csv | row 1 (validation study ...06090015), columns saved_score, saved_probability, tier; in the screenshot and the meter |
| 4 | Tier cutoffs | 0.149 / 0.612 | reports/decision_log.md | line 50: cutoffs 0.14878 and 0.61200 from simulate_h3.cutoffs() on validation; also reports/limitations.md line 19 |
| 4 | Other numbers inside the screenshot (study ID tail) | as captured | deck/assets/demo.png | app output for validation study A, demo mode; app/app.py |
| 5 | Numbers inside the worklist screenshots (arrival numbers, probabilities, ID tails) | as captured | deck/assets/worklist_fifo.png, worklist_sorted.png | app output (src/worklist.py) for the cached validation studies; illustrative, not results |
| 5 | Numbers inside the Queue lab screenshot (axes, break-even 0.60) | as captured | deck/assets/lab.png | app output (src/queue_lab.py) reading results/h2_sweep.csv and results/h2_break_even.csv at the saved setting |
| 6 | AUC internal test | 0.816 [0.707, 0.919] | results/sealed_headline.csv | row internal, column auc |
| 6 | AUC shifted set | 0.767 [0.693, 0.830] | results/sealed_headline.csv | row shifted, column auc |
| 6 | AUC drop (H1) | 0.049 [-0.082, 0.171] | results/sealed_h1.csv | row 'AUC drop (internal - shifted)' |
| 6 | Calibration slope internal | 0.869 [0.391, 2.059] | results/sealed_headline.csv | row internal, column slope |
| 6 | ECE internal | 0.157 | results/sealed_headline.csv | row internal, column ece |
| 6 | Calibration slope shifted, raw | 0.709 [0.501, 0.974] | results/sealed_headline.csv | row shifted, column slope |
| 6 | ECE shifted, raw | 0.125 | results/sealed_headline.csv | row shifted, column ece |
| 6 | Calibration slope shifted, cross-fitted Platt | 0.956 [0.671, 1.323] | results/sealed_shift_calibration.csv | row 'cross-fitted Platt on shifted', column slope |
| 6 | ECE shifted, cross-fitted Platt | 0.065 | results/sealed_shift_calibration.csv | row 'cross-fitted Platt on shifted', column ece |
| 6 | Seed AUC SD internal / shifted | 0.005 / 0.006 | results/sealed_seed_auc.csv | column sd |
| 6 | Study counts on tiles | 78 / 175 | results/audit_per_split.csv | rows test, shifted |
| 6 | Axis tick labels, ideal slope 1, ECE ideal 0, no-drop line 0.0 | scale marks, not data | deck/build/charts.py | slope_forest and auc_drop axes: slope 0, 0.5, 1, 1.5, 2; AUC drop -0.1, 0.0, 0.1, 0.2; 1 is the definition of a perfect slope, 0 of a perfect ECE |
| 7 | FIFO bleed P95 wait, main setting (simulation) | 61.6 min | results/h2_sweep.csv | rows utilization 0.85, readers 2, prevalence 0.1, median 10.0; column fifo_bleed_p95 (61.606...) |
| 7 | P95 change at AUC 0.80 (simulation) | -41.2 [-46.6, -36.2] min | results/h2_sweep.csv | same rows, auc 0.8; mean_diff, ci_low, ci_high |
| 7 (notes) | P95 change at AUC 0.50, random order (simulation) | +22.3 min | results/h2_sweep.csv | same rows, auc 0.5; mean_diff |
| 7 | Curve points AUC 0.50 to 0.99 (simulation) | plotted, not labelled | results/h2_sweep.csv | same rows; auc, mean_diff, ci_low, ci_high |
| 7 | Break-even AUC, main setting | 0.60 | results/h2_break_even.csv | row 0.85, 2, 0.1; column break_even_auc (0.6) |
| 7 | Break-even AUC range, all settings | 0.50 to 0.65 | results/h2_break_even.csv | min and max of column break_even_auc |
| 7 | This model's AUC band on the chart | 0.767 to 0.816 | results/sealed_headline.csv | column auc, rows shifted and internal |
| 7 | Assumed setting: utilization / readers / bleed share / median read | 0.85 / 2 / 10% / 10 min | results/h2_sweep.csv | columns utilization, readers, prevalence, median_read_min of the plotted rows |
| 7 | Axis tick labels (AUC 0.5, 0.6, 0.7, 0.8, 0.9, 1.0; minutes -60, -40, -20, 0, +20, +40) | scale marks, not data | deck/build/charts.py | h2_curve axes; FIFO 0 is the reference line |
| all | Slide counters (n / 9), step numbers 1 to 7, illustration of 10 queue tokens with 2 bleeds | labels, not data | config.yaml | deck.queue_demo (illustrative, not results) |
| 8 | H3 B0 / B1 / B2 (simulation) | 21.6 / 23.2 / 13.3 min | results/h3_main.csv | columns B0, B1, B2 |
| 8 | Settings-only baseline AUC | 0.813 [0.708, 0.904] | results/sealed_baseline.csv | row 'Metadata baseline AUC (internal test)' |
| 8 | Image minus baseline AUC | 0.003 [-0.104, 0.115] | results/sealed_baseline.csv | row 'Difference (image - baseline)' |
| 8 | ECE internal / shifted | 0.157 / 0.125 | results/sealed_headline.csv | column ece |
| 9 | Settings-only baseline AUC | 0.813 | results/sealed_baseline.csv | row 'Metadata baseline AUC (internal test)' |
