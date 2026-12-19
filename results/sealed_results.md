# Sealed results

Scored once on 2026-11-09 22:49. Recipe: {"lr": 0.003, "k": 10, "threshold": 0.01, "max_slabs": 48, "weight_decay": 0.0001, "seeds": [0, 1, 2], "chosen_by": "mean validation AUC across seeds, then validation loss", "epochs_seed0": 31, "epochs_seed1": 42, "epochs_seed2": 33}

## Headline (3-seed mean logit, Platt from validation)
| set | studies | bleeds | bleed_pct | auc | sens_at_90spec | ece | brier | slope | intercept |
|---|---|---|---|---|---|---|---|---|---|
| internal | 78 | 31 | 39.7 | 0.816 [0.707, 0.919] | 0.677 [0.121, 0.886] | 0.157 [0.122, 0.254] | 0.170 [0.122, 0.219] | 0.869 [0.391, 2.059] | -0.091 [-0.647, 0.646] |
| shifted | 175 | 104 | 59.4 | 0.767 [0.693, 0.830] | 0.442 [0.296, 0.615] | 0.125 [0.085, 0.194] | 0.200 [0.167, 0.237] | 0.709 [0.501, 0.974] | -0.253 [-0.656, 0.117] |

## AUC per seed
| set | seed0_auc | seed1_auc | seed2_auc | min | max | sd | ensemble_auc |
|---|---|---|---|---|---|---|---|
| internal | 0.819 | 0.807 | 0.814 | 0.807 | 0.819 | 0.005 | 0.816 |
| shifted | 0.767 | 0.759 | 0.775 | 0.759 | 0.775 | 0.006 | 0.767 |

## H1: NOT SUPPORTED
| quantity | estimate |
|---|---|
| AUC drop (internal - shifted) | 0.049 [-0.082, 0.171] |
| ECE rise (shifted - internal) | -0.032 [-0.131, 0.041] |
| Brier rise (shifted - internal) | 0.030 [-0.029, 0.089] |

## Metadata baseline (internal test)
| quantity | estimate |
|---|---|
| Image model AUC (internal test) | 0.816 |
| Metadata baseline AUC (internal test) | 0.813 [0.708, 0.904] |
| Difference (image - baseline) | 0.003 [-0.104, 0.115] |
| Pooled within-group AUC | 0.755 [0.554, 0.926] |
| Conditions met (diff >= 0.05, diff CI > 0, pooled CI > 0.50) | [False, False, True] |

Verdict: the image model scored higher, but this study does not show it clearly beats scan settings alone.
Pooled within-group AUC is more than 0.05 below the overall AUC.

## Single groups (descriptive only)
| level | group | bleeds | normals | auc |
|---|---|---|---|---|
| model | kernel | thickness | Aquilion PRIME | FC23 | <1 mm | 2 | 4 | not evaluable |
| model | kernel | thickness | Aquilion PRIME | FC62 | <1 mm | 1 | 0 | not evaluable |
| model | kernel | thickness | Aquilion PRIME | FC64 | <1 mm | 1 | 0 | not evaluable |
| model | kernel | thickness | Aquilion PRIME | FC68 | <1 mm | 2 | 0 | not evaluable |
| model | kernel | thickness | Aquilion PRIME | FC68 | >=3.5 mm | 0 | 2 | not evaluable |
| model | kernel | thickness | Aquilion PRIME | unknown | <1 mm | 1 | 0 | not evaluable |
| model | kernel | thickness | Aquilion Prime SP | FC21 | <1 mm | 1 | 0 | not evaluable |
| model | kernel | thickness | Aquilion Prime SP | FC23 | 1 to <1.5 mm | 4 | 25 | not evaluable |
| model | kernel | thickness | Aquilion Prime SP | FC26 | 1 to <1.5 mm | 2 | 7 | not evaluable |
| model | kernel | thickness | Aquilion Prime SP | FC26 | <1 mm | 12 | 7 | 0.798 [0.511, 1.000] |
| model | kernel | thickness | Aquilion Prime SP | FC62 | <1 mm | 1 | 0 | not evaluable |
| model | kernel | thickness | Aquilion | FC62 | <1 mm | 1 | 2 | not evaluable |
| model | kernel | thickness | Aquilion | FC68 | 1 to <1.5 mm | 1 | 0 | not evaluable |
| model | kernel | thickness | Aquilion | FC68 | <1 mm | 2 | 0 | not evaluable |
| kernel | FC21 | 1 | 0 | not evaluable |
| kernel | FC23 | 6 | 29 | 0.540 [0.167, 0.900] |
| kernel | FC26 | 14 | 14 | 0.796 [0.600, 0.959] |
| kernel | FC62 | 3 | 2 | not evaluable |
| kernel | FC64 | 1 | 0 | not evaluable |
| kernel | FC68 | 5 | 2 | not evaluable |
| kernel | unknown | 1 | 0 | not evaluable |
| model | Aquilion | 4 | 2 | not evaluable |
| model | Aquilion PRIME | 7 | 6 | 0.667 [0.286, 1.000] |
| model | Aquilion Prime SP | 20 | 39 | 0.845 [0.728, 0.942] |

## Shifted-set calibration
| scores | auc | ece | brier | slope | intercept |
|---|---|---|---|---|---|
| raw (validation Platt) | 0.767 [0.693, 0.830] | 0.125 [0.085, 0.194] | 0.200 [0.167, 0.237] | 0.709 [0.501, 0.974] | -0.253 [-0.656, 0.117] |
| prior-shift corrected (oracle) | 0.767 [0.693, 0.830] | 0.188 [0.139, 0.261] | 0.231 [0.190, 0.274] | 0.709 [0.501, 0.974] | -0.834 [-1.383, -0.368] |
| cross-fitted Platt on shifted | 0.762 [0.689, 0.826] | 0.065 [0.052, 0.146] | 0.193 [0.168, 0.222] | 0.956 [0.671, 1.323] | 0.023 [-0.342, 0.368] |

## Shifted set by maker (descriptive only)
| maker | studies | bleeds | auc |
|---|---|---|---|
| GE MEDICAL SYSTEMS | 81 | 56 | 0.734 [0.619, 0.837] |
| Philips | 19 | 12 | 0.869 [0.671, 1.000] |
| SIEMENS | 75 | 36 | 0.726 [0.609, 0.831] |
