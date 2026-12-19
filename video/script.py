"""Storyboard and narration for the explainer video.

Each scene: narration text (read by the offline Windows voice) and the pictures shown while it is read.
Pictures: ("slide", n)   slide n of the HTML talk (final state), from presentation/preview_html/
          ("app", name)  a frame recorded from the real app by video/capture_app.py (tall frames scroll)
Third item: an optional caption line shown at the bottom (words and numbers also in the narration).
Numbers here are read from the saved results by the same files the talk uses; they are spelled out so the voice says them well.
"""

SCENES = [
    {"id": "hook", "pictures": [("slide", 1, "Calibration Drift in AI Head-CT Triage")],
     "text": "A person has a bleed in their brain, and their scan is sitting in a queue. Hospitals now use artificial intelligence to move such scans to the front. "
             "But an AI trained on one kind of scanner can behave differently on another. This video explains my research project: what I measured, every number I found, "
             "what each number means, and the machine learning ideas behind it. It is a research and simulation study. It is not a medical device, and it is not for patient care."},

    {"id": "problem", "pictures": [("slide", 2, "FIFO: first come, first served")],
     "text": "Normally scans are read in arrival order. This is called first in, first out, or F I F O. If a bleed arrives behind seven other scans, it waits for all of them. "
             "Triage means deciding who is looked at first. An AI triage tool gives every scan a score, and the scans with high scores move up the list. "
             "The risk I study is this: the tool is tested at one site, then installed at another, with different scanners and settings. "
             "Two things can drift. The ranking can get worse, and the confidence, meaning the percentages it reports, can become wrong. I call that calibration drift."},

    {"id": "hypotheses", "pictures": [("slide", 3, "Three hypotheses, written before testing")],
     "text": "I wrote three hypotheses down, with pass or fail rules, before I looked at any test result. This is called preregistration, and it stops me from moving the goalposts. "
             "Hypothesis one: on scanners the AI never saw, the ranking falls and the calibration gets worse. "
             "Hypothesis two: in a simulated hospital, AI ordering only beats first come first served above a break-even level of AI quality. "
             "Hypothesis three, which is exploratory: repairing the calibration on the new scanners wins back lost benefit."},

    {"id": "data", "pictures": [("slide", 4, "699 studies: 367 train, 79 validation, 78 internal test, 175 shifted")],
     "text": "The data is six hundred ninety nine head C T studies from one Moscow dataset, after I removed repeated scans and studies whose labels the reports contradicted. "
             "I split them by scanner maker. Training, validation and internal test come only from Toshiba: three hundred sixty seven for training, seventy nine for validation, and seventy eight for the internal test. "
             "The shifted set is every study from G E, Siemens and Philips scanners, one hundred seventy five studies, and it is never used to fit anything. "
             "Each split plays a role. Training teaches the model. Validation is where I make every choice, such as settings and cutoffs. "
             "The two test sets are sealed: I scored each exactly once, at the very end, so the result is an honest exam. "
             "The bleed rate is thirty nine percent in the Toshiba data and fifty nine percent in the shifted set. That difference matters later, because it also moves the probabilities."},

    {"id": "pipeline", "pictures": [("slide", 5, "CT study to score, probability and tier")],
     "text": "Here is how one scan becomes a result. First I keep the series with the most slices. Pixels are converted to Hounsfield units, the physical density scale of C T, where water is zero. "
             "Thin slices are averaged into slabs of about five millimetres. Then I apply the brain window: centre forty, width eighty, so densities from zero to eighty are stretched to black through white, and everything else is clipped. "
             "Each slab is resized to two hundred twenty four by two hundred twenty four. Slabs with almost no tissue, under one percent, are dropped, and at most forty eight slabs are kept. "
             "Only pixels go into the model. Scanner name, kernel and thickness are never inputs."},

    {"id": "ml", "pictures": [("slide", 5, "Frozen ResNet50 → 2,048 numbers → top 10 mean"), ("app", "demo_top", "Slab score profile: the top 10 slabs drive the score")],
     "text": "Now the machine learning. A ResNet fifty is a neural network with fifty layers, already trained on millions of everyday photographs. I use it frozen, which means its weights are not changed. "
             "This is called transfer learning: it turns each slab into a vector of two thousand forty eight numbers that describe its visual patterns. It never saw a C T scan in training. "
             "On top I train one small linear layer. It gives each slab a score, a single number where higher means more suspicious. "
             "A study has many slabs but only one label, so I combine them with top k pooling: the study score is the mean of its ten highest slab scores. "
             "That way a bleed visible on only a few slabs can still decide the result. This chart from the app shows each slab's score along the scan, with the top ten filled in. "
             "It shows which slabs drove the score, not where anything is. "
             "Training details: bleeds are fewer than normals, so a weighted loss makes both classes count equally. I stop training when the validation loss stops improving, and I choose the learning rate and ten on validation data only. "
             "I train three times with different random seeds and average the three scores, so no single lucky run decides."},

    {"id": "calibration", "pictures": [("slide", 6, "p = sigmoid(0.9637 × score − 1.2092)")],
     "text": "A score is not a probability. Calibration turns it into one that can be trusted: when the model says seventy percent, about seventy in a hundred of those scans should be bleeds. "
             "I use Platt scaling, a tiny logistic formula with two numbers fitted on validation data only. The scale is point nine six three seven and the shift is minus one point two zero nine two. "
             "The example is a real validation study: score two point six three becomes probability point seven nine. "
             "Platt scaling never changes the order of scores, so it cannot change the ranking. "
             "Two cutoffs turn probabilities into tiers. Routine is below point one four nine: that cutoff keeps ninety five percent of validation bleeds above it. "
             "Urgent is at or above point six one two: the point where ninety percent of validation normals fall below it. Everything between is uncertain. "
             "I fixed these rules on validation data before any test result existed."},

    {"id": "h1", "pictures": [("slide", 7, "AUC 0.816 → 0.767; drop 0.049 [−0.082, 0.171]")],
     "text": "Now the results. A U C is the chance that the model gives a randomly chosen bleed a higher score than a randomly chosen normal scan. Point five is guessing and one is perfect. "
             "On the internal Toshiba test the A U C was point eight one six, and on the other scanners point seven six seven. "
             "Each has a ninety five percent confidence interval, made by bootstrap: I resample the studies thousands of times and see how much the number moves. "
             "The drop is point zero four nine, but its interval runs from minus point zero eight two to plus point one seven one, so it includes zero. With only seventy eight and one hundred seventy five studies, I cannot say there was a drop. "
             "For calibration I use E C E, the average gap between stated percentage and real share, where zero is ideal. It was point one five seven on Toshiba and point one two five on the other scanners, so it did not get worse. "
             "Refitting Platt scaling on the new scanners, using cross fitting, which means never scoring a study with a fit that saw it, brought E C E down to point zero six five. "
             "The calibration slope, where one is ideal, went from point eight six nine to point seven zero nine to point nine five six after the repair. Hypothesis one is not supported."},

    {"id": "shortcut", "pictures": [("slide", 8, "Settings only: 0.813   Image model: 0.816")],
     "text": "The most important check is this. I built a model that sees no image at all, only the scanner model, the convolution kernel and the slice thickness. It scored an A U C of point eight one three, almost identical to my image model's point eight one six. "
             "The difference is point zero zero three, with an interval from minus point one zero four to plus point one one five. So I cannot show that the image model beats scan settings alone. "
             "In this dataset, bleeds and normals were collected in separate batches, so settings can leak the label. This is called a shortcut. "
             "When I compare only scans with the same settings, the A U C drops to point seven five five, a hint, not proof, that part of the score comes from settings. "
             "The lesson: a good A U C is not enough. Always check what a model without images can do."},

    {"id": "app1", "pictures": [("app", "demo_top", "Demo mode: validation studies only"), ("app", "demo_full", "Score 2.63 → probability 0.79 → Urgent"),
                                 ("app", "live_typed", "Live mode: a DICOM folder on this laptop"), ("app", "live_scoring", "Runs the same pipeline on the CPU"),
                                 ("app", "live_result", "Live result: Urgent, probability 0.79")],
     "text": "I also built a small app, running only on this laptop. Demo mode shows saved validation studies as a report card: the score, the calibrated probability, and the tier, always as a word, a shape and a colour. "
             "The card shows the top slabs, a chart that places the study among the validation studies, and where the probability sits against the two cutoffs. "
             "It never says a bleed was found and never shows the dataset label. "
             "Live mode scores a real DICOM folder. It runs the exact preprocessing and feature code from my notebooks on the processor, then the same three heads, Platt scaling and tiers. It takes about ten seconds. "
             "Live scores differ from the saved scores by a few hundredths, because the original features were computed on a graphics card in half precision, and I traced the gap to that step rather than adjusting anything. "
             "Studies from the two sealed test sets are refused before a single pixel is read."},

    {"id": "app2", "pictures": [("app", "worklist_sorted", "Worklist sorted by probability"), ("app", "worklist_fifo", "FIFO view: arrival order"),
                                 ("app", "worklist_card", "Click a row to open its card")],
     "text": "The worklist shows a simulated queue of ten validation studies. Sorted by calibrated probability, the highest come first. The F I F O view shows the same rows in arrival order. "
             "When I add the scan I just scored, it lands fourth, because three studies have slightly higher probabilities. Clicking a row opens its full card. This is illustrative: it shows no waiting times, because those come from the simulation."},

    {"id": "sim", "pictures": [("slide", 9, "Break-even AUC 0.60 (simulation, assumed values)"), ("app", "lab_saved", "Queue lab: the saved main setting"),
                                ("app", "lab_live", "A new setting, run live: break-even still 0.60")],
     "text": "Does a better ranking really get bleeds read sooner? To test that I simulate a reading room. Scans arrive at random, readers take a random time to read each one, and a policy decides who goes next. "
             "Every hospital number is an assumption, not a measurement. The main setting has two readers, busy eighty five percent of the time, ten percent bleeds, and a median read time of ten minutes. "
             "I simulate two thousand arrivals, fifty times, with the same arrivals for every policy. That is called paired seeds. "
             "The outcome is the ninety fifth percentile wait of bleeds: the wait that only the slowest five percent exceed. With first come first served it is sixty one point six minutes. "
             "With an AI of quality point eight, it falls by forty one point two minutes, with an interval from minus forty six point six to minus thirty six point two. "
             "A random AI, A U C point five, makes the slowest bleeds wait twenty two minutes longer. "
             "The break-even A U C is the lowest quality at which AI ordering clearly wins: point six zero. Across all the settings I tried it stayed between point five and point six five. My model sits at point seven seven to point eight two, well above it. "
             "So hypothesis two is supported, in simulation. In the app's Queue lab you can move the sliders yourself. Here, with fifteen percent bleeds and thirteen minute reads, a setting I never saved, the simulator runs live and the break-even is still point six zero."},

    {"id": "h3", "pictures": [("slide", 11, "B0 21.6 · B1 23.2 · B2 13.3 minutes (simulation)")],
     "text": "Hypothesis three asked whether repairing calibration on the new scanners wins back lost benefit. First I need a loss. B zero is the minutes saved on the internal scores, twenty one point six. "
             "B one is the minutes saved on the shifted scores with the original calibration: twenty three point two, slightly more, not less. So nothing was lost, and the rule says the hypothesis cannot be tested. "
             "B two, after recalibrating, was thirteen point three: the repair made bleeds wait about ten minutes longer. "
             "The reason is that fewer scans crossed the Urgent cutoff. Better probabilities need cutoffs that are checked again. When I re-derived the cutoffs too, as a post hoc, exploratory step, the benefit became twenty six point eight."},

    {"id": "close", "pictures": [("slide", 10, "What it means")],
     "text": "To summarize. Hypothesis one was not supported, hypothesis two was supported in simulation, and hypothesis three could not be tested. "
             "Two lessons. First, a good A U C is not enough: check what a model without images can do. Second, better calibrated is not automatically faster for patients: whenever probabilities change, check the cutoffs again. "
             "The limits are real. The test sets are small, the data is from one city, bleeds and normals came in separate batches, my report checks had no doctor, and the queue results are simulations with assumed numbers. "
             "The next step is a second hospital, with doctor checked labels. Thank you for watching."},
]
