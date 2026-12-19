# Results in plain language

*For reading aloud. Every number comes from `results/` and is listed in `reports/poster_numbers.csv`.*

## What I asked

Hospitals use AI to move brain-bleed scans to the front of the reading queue. I asked: when the AI meets scans from different scanners, does it get worse, does its confidence become wrong, and does fixing its confidence help patients get read sooner?

## What I did

I used 699 head CT scans from Moscow, after removing 88 repeated scans and 13 scans whose labels or contents were wrong. I trained the AI only on Toshiba scanners and tested it twice, once: on 78 new Toshiba scans and on 175 scans from GE, Siemens and Philips scanners. I wrote down my hypotheses and pass/fail rules before seeing any test result.

## What I found

**1. The AI ranks bleeds above normal scans fairly well.** Its AUC was 0.82 on new Toshiba scans and 0.77 on the other scanners. AUC is the chance that the AI gives a random bleed a higher score than a random normal scan; 0.5 is guessing and 1.0 is perfect.

**2. But I cannot show it actually sees bleeds.** A simple model that saw no images at all, only the scanner model and its settings, scored 0.81. The difference was too small to count. When I compared only scans with the same settings, the AI scored 0.76, a hint (not proof) that part of its score comes from the settings. This is the most important lesson of the project: a good AUC is not enough; you must check what the AI really learned.

**3. H1 was not supported.** The drop from 0.82 to 0.77 on other scanners was too small to tell apart from no drop, with this many scans. Calibration did not get worse either. ("Calibration" means: when the AI says 70%, is it right about 70% of the time?)

**4. H2 was supported, in simulation.** In a simulated reading queue with assumed hospital numbers, sorting by AI score only helped bleeds when the AI's AUC was above about 0.60. Below that it was no better than first come, first served, and a random AI made the slowest bleeds wait 22 minutes longer. My AI's 0.77 to 0.82 is well above that line.

**5. H3 could not be tested.** H3 asked whether fixing the AI's confidence on the new scanners wins back benefit lost to the scanner change. Under my preregistered rule, that question only makes sense if some benefit was lost first, and none was: the new scanners gave a slightly *larger* benefit (23.2 versus 21.6 minutes faster for the slowest 5% of bleeds). That happened only because the AI's raw scores on the new scanners ran high, so more bleeds crossed the "Urgent" cutoff. When I recalibrated those scores, the probabilities became more accurate, but bleeds were read about 10 minutes later, because fewer crossed the cutoff. Part of that recalibration effect is not about scanners at all: the recalibration also absorbs the difference in bleed rate between the groups (39% versus 59%).

## What it means

Better-calibrated is not automatically better for patients: whenever an AI's probabilities change, its cutoffs need checking too. And before trusting any medical AI score, check whether a model without images can do just as well.

## Limits

Small test sets with wide uncertainty; the scanner groups come from one city's data; batch and label are mixed in this dataset; my report checks were done by an AI assistant without a doctor; and every queue result is a simulation with assumed numbers. This is a research study, not a medical device. The full list is in `reports/limitations.md`.
