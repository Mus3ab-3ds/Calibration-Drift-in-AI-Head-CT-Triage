# Speaker notes

Target: about 4.8 minutes (285 s). Keys: arrows or space to move, N notes, F full screen, R replay a slide's animation.

## Slide 1 (20 s)

Good morning. We are Mohamed Khalifa and Magdy Mohamed. Hospitals now use AI to move likely brain bleeds to the front of the reading list. We asked a simple question: if that AI meets scans from a different scanner maker, how much of its benefit is left? This is a research prototype, tested in simulation. It is not a medical device.

## Slide 2 (35 s)

Most hospitals read head CT scans in the order they arrive, so a bleed can sit behind a line of normal scans while the clock runs. AI triage tools give every scan a score and push likely bleeds to the top. They are usually checked on the same scanner maker they were trained on. Our question is what happens on a new maker. Does the ranking hold? Does the confidence stay honest? That honesty is what calibration means. And does the queue still get faster?

## Slide 3 (35 s)

Here is the pipeline, left to right. We take the CT series with the most slices, convert it to Hounsfield units, stack thin slices into slabs of about five millimetres, and view each slab through a brain window. A ResNet50 trained on everyday photos turns each slab into features. We never retrained it. Only a small linear head learns, with three random seeds. The study score is the mean of the ten highest slab scores, and Platt scaling turns it into a probability. We trained only on Toshiba scans. Then we scored two sealed sets, one time: new Toshiba scans and 175 scans from GE, Siemens and Philips.

## Slide 4 (30 s)

This is our app, running on one laptop with nothing sent online. Here it shows a saved validation study. The card gives three things. The score is the average of the ten strongest slabs. The probability is that score after calibration on validation data. The tier comes from two cutoffs, also set on validation data: below 0.149 is Routine, 0.612 and above is Urgent. Every tier has a word, a shape and a colour, so it never depends on colour alone. The card never says a bleed was found.

## Slide 5 (30 s)

Two more parts of the app. On the left is the worklist. It starts in arrival order. Then the same studies are sorted by probability, and the Urgent ones rise to the top. On the right is the queue lab. It runs the same simulator we used for our second hypothesis, so you can change how busy the readers are and watch what happens to bleed waiting times. The app also has a live mode for a DICOM folder, but live scores are not part of our results.

## Slide 6 (40 s)

Now the sealed results. On new Toshiba scans the AUC was 0.816. On the other makers it was 0.767. The drop of 0.049 has a confidence interval from minus 0.082 to 0.171, which includes zero. So our first hypothesis was not supported: with this many scans we cannot tell the drop from chance. Calibration looked different. Watch the dots: each starts at the ideal slope of one. On the other makers the slope drifted to 0.709, and its whole interval sits below one, which means the probabilities were too extreme. When we refitted Platt scaling on the new makers' own labelled scans, the slope came back to 0.956 and the calibration error fell to 0.065. The three seeds agreed closely, with standard deviations of 0.005 and 0.006.

## Slide 7 (40 s)

Better ranking only matters if it changes waiting times, so we built a queue simulation with assumed hospital numbers, not measurements. On the left, the same arrivals in two orders: the AI pulls the bleeds forward. On the right, each point is a simulated AI with a given AUC. Below zero means the slowest bleeds are read sooner than with first in, first out. With FIFO, the slowest five percent of bleeds waited 61.6 minutes or more. At an AUC of 0.8, AI order cut that by 41.2 minutes. A random AI made it 22.3 minutes worse. AI order beat FIFO from an AUC of 0.60, and our model, at 0.767 to 0.816, sits well above that line. So our second hypothesis was supported, in simulation.

## Slide 8 (35 s)

Here is the scorecard. Hypothesis one, a real drop on new makers, was not supported. The drop was inside the noise, and calibration error did not rise. Hypothesis two was supported in simulation: there is a break-even AUC, about 0.60, and our model is above it. Hypothesis three could not be tested, because no benefit was lost on the new makers, so there was nothing to win back. Recalibration made the probabilities more accurate, but fewer bleeds crossed the Urgent cutoff, so the tier benefit fell from 23.2 to 13.3 minutes. Our biggest lesson: a model that saw only the scanner settings, no images at all, scored 0.813. A good AUC does not prove the model looks at the bleed. Our work was reviewed by a biomedical engineer, who signed a letter of support.

## Slide 9 (20 s)

To close, three things we would tell anyone deploying an AI triage tool. First, test it on every new scanner maker, for ranking and for calibration. Second, if you recalibrate, recheck the cutoffs, because the tiers change too. Third, compare it with a model that only sees scan settings, because a high AUC can come from scan settings alone. Our code and results are on GitHub through this QR code. Thank you.
