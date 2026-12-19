# Preregistration

**Status: CONFIRMED by the user on 2026-11-09.** Amended the same day, before any image model result, to set the shifted set and H3 (see the decision log). No items remain open. Written 2026-11-07. Any later change must be logged in `reports/decision_log.md` with the reason.

No test-set result has been computed at the time of writing.

## Data

- Dataset: MosMedData-CT-HEMORRHAGE type VIII. The audit found 712 unique study ids, not the 800 stated in the README.
- Label: `hemorrhage = 1` if `ICH` is `hemorrhage`, `0` if `normal`.
- **Scanner split.** Train, validation and internal test come only from Toshiba studies: 70/15/15, stratified by label, seed 42. **Shifted test set = all non-Toshiba studies (GE, Siemens, Philips), fully held out.** Counts: train 367 (144 bleeds), validation 79 (31), internal test 78 (31), shifted 175 (104). Bleed rate is 39% inside Toshiba and 59% in the shifted set.
- The unit is the study, because PatientID is blank in the headers, so one patient per study cannot be verified.
- "Other makers" is a mix of three makers (GE 81, Siemens 75, Philips 19 studies), so the shift is not one scanner. Per-maker results are descriptive only.
- Maker by batch and label: `results/audit_maker_batch.csv`. Every maker has bleeds only in bleed batches and normals only in normal batches, so batch cannot be separated from label in any maker group.
- Excluded: the study marked "Study of neck", and studies excluded by the report rule below. Excluded studies are removed, never relabelled. Their IDs and reasons are saved in `data/exclusions.csv`, and the counts are reported.

### Report rule

Fixed before any image model result exists. All batches are screened in both directions. A keyword screen selects reports, and a person makes the decision.

- **Labelled normal:** excluded if the report clearly describes intracranial blood at this scan, whether acute, chronic or resolving.
- **Labelled bleed:** excluded if a report exists and describes no intracranial blood at this scan.
- A past bleed that the report says is gone does not count as blood at this scan.
- Blood outside the skull, such as a scalp or facial hematoma, does not count.
- Unsure wording, such as "hemorrhage?" or "cannot exclude", is not clear, so the study is kept.
- A missing report cannot be screened. The study keeps its label and is counted as a limitation.
- The screen and review use report text and labels only, not images or model output. They are applied before the split is finalised, so test studies are treated in the same way.
- Limitation: studies the keyword screen did not select were not read by a person.
- Applied 2026-11-08: 12 studies excluded (10 labelled normal, 2 labelled bleed), leaving 699. The user delegated the decisions to Claude; no medically trained reader checked them. This is stated as a limitation.

## Preprocessing

- One series per study: the series with the most slices.
- Series thinner than 2.5 mm: average adjacent slices to about 5 mm, in Hounsfield units, before windowing.
- Keep all slabs when a study has up to 48. A study with more is reduced to 48, evenly spaced by z-position. The slab count per study is measured in the 20-study test and reported by label, because a count that differs by label could itself affect top-k scores.
- Brain window: center 40 HU, width 80 HU, scaled to [0, 1], resized to 224x224, replicated to 3 channels.

## Model

- Frozen ImageNet ResNet50 features, with a small head trained on them. Patient logit is the mean of the top-k slice logits, with k chosen on validation only. Three random seeds.
- ~~Temperature scaling, fitted on validation only.~~ **Amended 2026-11-09, before any sealed result: Platt scaling** (one scale and one bias on the averaged logit), fitted on validation only. Reason: the weighted training loss shifted all scores toward a 50/50 bleed rate. On validation, temperature alone left ECE 0.196, slope 2.24 and intercept -1.39, because a temperature cannot remove a shift. Platt scaling never changes the ranking or the AUC.
- **Recipe search amended 2026-11-09, before any sealed result:** the first grid (lr 0.0001-0.001, k 1-5) put the winner at its edge (lr 0.001, k 5). Final grid, on validation only: lr 0.0001, 0.0003, 0.001, 0.003 and k 1, 3, 5, 7, 10. There is no further extension. The winner is the recipe even if it sits at the new edge.
- **Seed combination (added 2026-11-09, before any sealed result):** the score for each study is the mean of the 3 seeds' logits. One temperature is fitted on validation using these averaged logits. Each set gets one headline AUC from this score. A table next to the headline gives each seed's AUC and the spread (min, max, SD). The headline is never switched to a single seed afterwards, even if one seed looks better.
- **Model inputs are image pixels only. Batch, scanner, kernel, thickness and date are never model inputs.**

## Hypotheses (brief section 7)

- **H1:** at the shifted set, AUC falls and calibration error rises. Supported if the AUC difference (internal minus shifted) has a bootstrap 95% CI above 0, and ECE or Brier is worse on the shifted set with a CI above 0. AUC and calibration are reported separately, with slope and intercept.
- **H2:** below a break-even AUC, score-based triage no longer beats FIFO. Supported if the synthetic sweep shows a clear AUC below which the paired difference against FIFO is not distinguishable from zero or is worse. Break-even AUC is reported for several loads and prevalences, with the real model's AUC placed relative to it.
- **H3 (exploratory):** recalibration on the new scanner group recovers part of the triage benefit lost to the shift.
  - B0 = benefit of the triage policy against FIFO, measured as the reduction in the 95th-percentile wait of true bleeds, using internal-test scores.
  - B1 = the same benefit using shifted-set raw (validation-temperature) scores.
  - B2 = the same benefit using shifted-set scores after cross-fitted **Platt** recalibration on the shifted set (amended 2026-11-09): fitted on some folds, applied to the others, never scored on the fold it was fitted on.
  - Calibration slope and intercept are reported separately. The Platt bias term absorbs part of the bleed-rate difference between groups (39% vs 59%), so part of any recalibration gain is a prevalence correction, not a scanner correction. This is stated with the result.
  - L = B0 - B1 (benefit lost to the shift). R = (B2 - B1) / L (share recovered).
  - **Testable only if** the 95% CI of L lies above 0. Otherwise H3 is reported as untestable.
  - **Supported if** R >= 0.5 and the 95% CI of (B2 - B1) lies above 0.
  - Exploratory and underpowered (175 shifted studies). It is cut first if time runs short.
  - **Policy:** the tiered policy (Urgent, Uncertain, Routine, FIFO within each tier), with tier thresholds fixed on validation. Pure sorting by score cannot test H3: recalibration never changes the order of scores within one stream, so B2 would always equal B1.
  - **Tier cutoffs (added 2026-11-09, after the sealed model scores but before any H3 result):** probabilities on the validation Platt calibration. Routine: below the probability that keeps 95% of validation bleeds at or above it. Urgent: at or above the probability where validation specificity is 90%. Specificity is used instead of precision because precision depends on the bleed rate (39% in validation vs 10% in the simulation). Uncertain: between the two.
  - **Main setting:** utilization 0.85, 2 readers, bleed rate 10% for every set, reached by resampling scores within each class, 50 paired seeds. Fixing the bleed rate stops the 39% vs 59% difference from driving L by itself. The H3 verdict uses this setting only.
  - **Sensitivity sweep (descriptive, does not change the verdict):** utilization 0.60 to 0.95, and bleed rates 5%, 20% and 30%.
  - Resampling within class assumes each class keeps its score distribution when the bleed rate changes. This is stated as an assumption.
  - H1 metrics (AUC, ECE, Brier, slope, intercept) use the real bleed rates of each set, not the resampled 10%.
  - CIs come from the 50 paired seeds, with studies resampled within each seed.

The shifted set is the non-Toshiba group above. PhysioNet is not used. The title and poster say "across scanner and protocol groups", not "across imaging centers".

### Simulator assumptions (added 2026-11-09, before any H2 or H3 result)

- Main values: median read time 10 minutes, log-spread 0.5, target time T = 30 minutes. These are assumptions, not hospital measurements.
- Sweep, labelled as assumptions: median read time 5, 10 and 15 minutes; T = 15, 30 and 60 minutes; utilization 0.60 to 0.95; readers 1 to 4; bleed rate 5, 10, 20 and 30%.
- The main outcome is the 95th-percentile wait of true bleeds. The share of bleeds read within T is a secondary outcome.
- Synthetic AUC grid 0.50 to 0.99 (0.50 and 0.55 added so a break-even near chance can be seen). Break-even AUC = the lowest AUC from which that AUC and every higher one beat FIFO with a paired 95% CI below zero. Fixed 2026-11-09, before any H2 result.

## Confound checks

These were added because scan settings differ between bleeds and normals (kernel: Cramer's V about 0.43).

### 1. Metadata-only baseline

- Logistic regression on scanner maker, scanner model, kernel and slice thickness of the chosen series, with no images and default settings. Script: `src/baseline_metadata.py`.
- Fitted on Toshiba train. Inside Toshiba, maker is constant, so the baseline uses model, kernel and thickness. Reported on train (cross-validated) and validation before the final evaluation, and on the internal test set once, at the final evaluation, with a study-level bootstrap 95% CI (2000 resamples).
- The comparison applies to the internal test set only. On the shifted set every model and kernel is unseen by the baseline, so it is not a meaningful comparison there.
- **What counts as clearly beating the baseline.** On the internal test set, on the same studies, using a paired study-level bootstrap of (image AUC minus baseline AUC), all of the following must hold:
  1. The difference is at least 0.05.
  2. The lower bound of its 95% CI is above 0.
  3. The lower bound of the 95% CI of the pooled within-group AUC is above 0.50.
- **Wording of the outcome:**
  - All three hold: "the image model clearly beats the metadata baseline."
  - The difference is positive but a condition fails: "the image model scored higher, but this study does not show it clearly beats scan settings alone."
  - The difference is 0 or below: "the image model did not beat scan settings alone."
- Cross-validated results cannot change this outcome. With 78 internal test studies the CI will be wide, so a failure may reflect low power. That is stated if it happens.

### 2. Group count table

Counts of bleeds and normals per scanner model x kernel x thickness group: `results/audit_group_counts.csv`. Regenerated after any exclusion.

### 3. Stratified AUC inside groups

- Evaluated on the internal test set, once, at the final evaluation.
- **Main stratified metric: pooled within-group AUC.** The chance that a bleed outscores a normal, comparing only pairs from the same scanner x kernel x thickness group, across all groups with both classes. Reported with a study-level bootstrap 95% CI.
- **Single-group results are descriptive only.** A group is shown on its own only if it has at least 5 bleeds and at least 5 normals in the test set, always with a CI. No conclusion rests on one group. Others are named as not evaluable, with their counts.
- If too few triple groups qualify, the same display rule is applied to kernel alone and scanner model alone.
- **Rule:** the pooled within-group AUC is reported beside the overall AUC. If it is lower than the overall AUC by more than 0.05, the conclusion must say part of the overall AUC may come from differences in scan settings.

### 4. Prior-shift baseline

- The bleed rate differs between groups (39% vs 59%), and a rate change alone makes probabilities miscalibrated even if the model is unchanged.
- On the shifted set, a prior-shift correction adds log(shifted odds) - log(internal odds) to each temperature-scaled logit. It uses the known shifted bleed rate, so it is an oracle correction, stated as such.
- Calibration (ECE, Brier, slope, intercept) is reported for raw, prior-shift corrected, and cross-fitted recalibrated scores. The gap between raw and prior-corrected shows how much miscalibration the bleed rate alone explains. AUC is identical for all three.

### 5. Secondary cross-validation on frozen features

- **Order:** (1) fix the full recipe (head, k, learning rate, epochs) using Toshiba train and validation only; (2) score the sealed internal test and the sealed shifted set once, for the headline results; (3) only then run this analysis. Nothing is changed after step 2.
- 5-fold cross-validation over **Toshiba studies only** (train, validation and internal test), stratified by label, with the fixed recipe and the same 3 seeds. Temperature is fitted inside each training fold on a held-out part of it. **Shifted-set studies are never in any fold.**
- Purpose: more out-of-fold scores for the pooled within-group AUC and the single-group display inside Toshiba. The scanner shift itself is measured by the held-out shifted set, not by cross-validation.
- Secondary and descriptive. It never replaces the headline results. Internal-test studies appear in its folds, so it cannot be used to choose or adjust anything.

## Priorities

With about 4 days left, in this order: features, head, calibration, internal and shifted metrics, break-even sweep (H2). If time runs short, H3 and the sensitivity checks (for example with and without neck slabs) are cut first, and the cut is reported.

## Sealing

Two sets are sealed: the Toshiba internal test set and the non-Toshiba shifted set. Neither is used for fitting, thresholds, temperature or model choice. Both are scored once, after this document is confirmed. The only later uses of shifted labels are the cross-fitted recalibration for H3 and the oracle prior-shift correction, both defined above. Counts of studies per split may be reported before then.

## Limits to state

Not clinically validated and not for patient use. Simulator parameters are assumptions. The split is by study, not verified patient. The shift mixes three makers, and batch is tied to the label in every maker group. Report-based screening is keyword-based and may miss cases.

## Deviations after the sealed scoring (2026-11-09 22:49)

Every change after the sealed sets were scored is listed here with its reason. None changes the model, the recipe, the calibration or the sealed numbers.

1. Tier cutoffs and simulator assumptions were set after the sealed model scores existed, but before any H2 or H3 result. Reason: these items were still open, and the user fixed them by rules that do not use sealed scores.
2. Added a side-by-side calibration table (slope, intercept, ECE with CIs) for the internal and shifted sets. It reformats numbers already computed; nothing is rescored.
3. Added leave-one-maker-out cross-validation as a secondary, descriptive analysis, run only after H2 and H3 and only if time allows. Reason: it estimates shift for each maker separately. It cannot change any preregistered verdict.
4. (2026-11-09, after the H2 result, before any H3 result) Note on H2: it uses synthetic bell-curve (binormal) scores and assumed hospital numbers (arrivals, read times, readers), not real model scores or measured hospital data. Sorting by raw score uses only the order of scores and ignores calibration, so H2 cannot show any effect of calibration. Only the tiered policy in H3, which uses probability cutoffs, can show a calibration effect.
5. (2026-11-09, after the H3 result) Post-hoc, descriptive: benefit of plain raw-score sorting next to the tiered policy, on the real internal and shifted scores, at the main setting and over the sweep. Reason: shows how much of the triage benefit depends on cutoffs rather than ranking.
6. (2026-11-09, after the H3 result) Post-hoc, exploratory: the shifted set is recalibrated and the tier cutoffs are re-derived on it with the same rule, both by cross-fitting. Clearly labelled post-hoc; it does not replace the preregistered H3 result (untestable).
7. (2026-11-09) Contrast-scan check: whether contrast-enhanced scans are linked to the label. Descriptive confound check.
8. (2026-11-09, after all preregistered results) Post-hoc neck sensitivity check: heads retrained with the frozen recipe after removing slabs more than 20 mm below the lowest detected brain slab. Descriptive; it does not replace the preregistered model or numbers.
