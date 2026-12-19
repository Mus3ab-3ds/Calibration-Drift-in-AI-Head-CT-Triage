# Limitations

Every number here comes from files in `results/` or `reports/`.

## Data

1. **The dataset differs from its README.** The README states 800 studies, 800 patients and 400/400 bleeds/normals. The label files hold 800 rows but only 712 unique study IDs: 88 studies in batch `0_100` repeat studies from other batches. After removing repeats, 1 neck study and 12 report-based exclusions, 699 studies remain (310 bleeds, 389 normals).
2. **Patients cannot be verified.** PatientID and sex are blank in every readable DICOM header. The split is by study, so one patient could, in principle, appear in two studies.
3. **Label noise.** A keyword screen of the radiology reports found studies whose reports contradict their label. 12 were excluded (10 labelled normal with blood described, 2 labelled bleed with none). These decisions were made by an AI assistant reading Russian reports, delegated by the student, with no medical reviewer. Studies the screen did not flag were not read by anyone. 5 studies have no report and could not be checked.
4. **Batch and label are inseparable.** In every scanner maker, bleeds come only from bleed batches and normals only from normal batches (`results/audit_maker_batch.csv`). Anything that differs between batches (time period, hospital mix, protocol) is mixed with the label, and this study cannot separate them.
5. **Dates are unusable.** 748 of 755 dated series show 2023-09-27, which looks like an export date, so a date confound cannot be tested.
6. **Contrast scans are more common among bleeds.** Reports describe contrast or CT angiography in 35 of 310 bleeds (11.3%) and 18 of 389 normals (4.6%), Fisher p = 0.0014 (`results/contrast_flags.csv`). Whether the chosen series is the contrast phase is not verified: a mid-level slab of 6 flagged studies showed no obvious vessel enhancement. Post-hoc, removing these studies barely changes the AUC (internal 0.816 to 0.803 [0.684, 0.916]; shifted 0.767 to 0.756 [0.684, 0.826]; `results/posthoc_auc_without_contrast.csv`), so contrast does not explain the model's score. An image-based contrast proxy was tried first and rejected, because its top-scoring studies were plain non-contrast scans.

## Model

7. **The image model is not shown to beat scan settings.** On the internal test, the image model's AUC is 0.816 and a model that sees only scanner model, kernel and slice thickness reaches 0.813 [0.708, 0.904]. The difference, 0.003 [-0.104, 0.115], fails the preregistered rule. The pooled within-group AUC, 0.755 [0.554, 0.926], sits 0.061 below the overall AUC. This is suggestive, not proof, that part of the score reflects scan settings rather than bleeds.
8. **Small test sets.** The internal test has 78 studies (31 bleeds) and the shifted set 175 (104 bleeds). Confidence intervals are wide, and H1 is underpowered: an AUC drop of 0.049 [-0.082, 0.171] cannot be told apart from no drop.
9. **The shift is a mix, not a new hospital.** Leave-one-maker-out cross-validation (post-hoc) gave held-out AUCs of 0.76 (GE), 0.79 (Siemens), 0.82 (Philips, 19 studies) and 0.76 (Toshiba, trained on 148 studies only), all with wide CIs (`results/leave_one_maker_out.csv`). The shifted set combines GE (81), Siemens (75) and Philips (19) scanners from the same Moscow data. It tests scanner and protocol groups, not a different center, population or country.
10. **Calibration and cutoffs come from 79 validation studies.** Platt scaling and the tier cutoffs (Routine below 0.149, Urgent at or above 0.612) carry the uncertainty of that small set.
11. **Preprocessing choices.** Slabs are 5 mm averages; a study keeps at most 48 slabs, evenly spaced, which thinned 85 studies (12%) including some brain slabs. Neck and skull-base slabs (median about 7 per study) are kept. The neck measure is approximate. Post-hoc, removing neck slabs (keeping 20 mm below the detected brain) changed AUC within the CIs: internal 0.816 to 0.825, shifted 0.767 to 0.788 (`results/posthoc_neck_sensitivity.csv`).
12. **One simple model.** A frozen ImageNet ResNet50 with a one-layer head. No fine-tuning and no other architectures were tried.

## Simulation

13. **Assumed hospital numbers.** Arrival rate, read times (median 10 minutes, log-spread 0.5), number of readers and the target time are assumptions, not measurements. They are swept, but no real hospital was modelled.
14. **H2 uses synthetic scores.** Bell-curve (binormal) scores with a chosen AUC, not the model's scores. Sorting by score uses only their order, so H2 cannot show any calibration effect.
15. **H3 resampling assumption.** To run every set at a 10% bleed rate, scores were resampled within each class. This assumes each class keeps its score distribution when the bleed rate changes.
16. **The queue is simplified.** One study type, no other urgent conditions, no interruptions, no reader fatigue, and every reader follows the AI order exactly.

## Process

17. **Changes after the sealed scoring** are listed with reasons in `PREREGISTRATION.md` (section "Deviations after the sealed scoring"). None changed the model, the recipe, the calibration or a sealed number.
18. **This is a research study, not a medical device.** The model is not clinically validated and must not be used for patient care.
