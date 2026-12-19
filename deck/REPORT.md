# REPORT: ISEF deck (ENBM-13)

Research prototype. Nothing was uploaded, published or shared. No keys were printed. No files were deleted. The one install (`segno`, for the QR code) went into `.pydeps_deck`, with approval.

## Files

| File | What it is |
|---|---|
| `deck/index.html` | Primary deck. One file, 1.4 MB, images and font embedded, no network requests. 9 slides, 16:9. |
| `deck/deck.pdf` | Print of the HTML deck, 9 pages, one per slide, final states. |
| `deck/deck.pptx` | Fallback. Each slide is a picture of the HTML slide's final state, with speaker notes and a fade transition. The text inside the pictures is not editable. |
| `deck/NUMBERS.md` | 45 rows: slide, number, value shown, source file, location in file. |
| `deck/DESIGN_TOKENS.md`, `deck/PLAN.md`, `deck/speaker_notes.md` | Tokens, plan, notes. |
| `deck/assets/raw/` and `deck/assets/` | Unmasked and masked app screenshots (2x). |
| `deck/build/` | Scripts (`capture.py`, `deck_numbers.py`, `charts.py`, `build_deck.py`, `verify.py`, `text_audit.py`, `crosscheck.py`, `build_pptx.py`) and check output in `deck/build/shots/`. |

Keys in the HTML deck: arrows, Space, PageUp/PageDown, Enter, Home, End; N for notes; F for fullscreen; R to replay a slide; click to advance. `?static` or reduced motion shows every final state at once. `?noloop` pauses the looping clock and pulse.

## What was checked, and the result

1. **Layout, 1920x1080 and 1280x720, all 9 slides** (`verify.py shots`, then viewing the renders). The script checks text outside the slide, clipped text, overlapping text boxes, cards running into the footer, and minimum rendered font size. Final run: no issues; smallest text 28 px at 1920 wide. Earlier runs found overlaps, a cut-off column and a card running into the footer; these were fixed and re-run. I looked at the 1920 renders of every slide. I looked at the 1280 renders only through the script's checks.
2. **Animations** (`verify.py anim`). For each slide the script waited until no CSS animation was running, then compared the frame with the `?static` frame. Slides 1 to 6 and 9: identical. Slides 7 and 8: a difference of a few edge pixels (4x1 and 71x4 px), which I take to be anti-aliasing at a card border; I did not trace it further. A frame at 250 ms differed from the final frame on slides 2 to 9, so something was moving. Slide 1 was already at its end state at 250 ms because it is shown on load. The check found a real bug on the way: pseudo-elements kept animating in static and reduced-motion mode. Fixed. With reduced motion on, all 9 slides equal their static frame at 150 ms and no animation runs. Keys N, right and left worked.
3. **NUMBERS.md against the sources** (`crosscheck.py`). It re-reads the result files with its own code, not the build code. 26 of 26 values agree: AUCs, slopes, ECE, AUC drop, cross-fitted slope and ECE, seed standard deviations 0.005 and 0.006, baseline AUC and difference, split sizes and bleed shares, FIFO P95, change at AUC 0.80, change at AUC 0.50, break-even and its range, H3 minutes, top-k, seeds, and the demo card values. Not re-read from a file: the numbers inside the app screenshots (they are pixels of the app output) and the tier cutoffs 0.149 and 0.612 (taken from `reports/decision_log.md` line 50, a text line).
4. **Text audit** (`text_audit.py`, slides plus notes plus aria labels). No banned words (detects, diagnoses, clinical benefit, cross-center and a few stock AI words), no em or en dashes, no "not X but Y" patterns, and every number in the text is in NUMBERS.md. Axis ticks, slide counters and step numbers are listed in NUMBERS.md as labels, not data. I also read all the speaker notes for humanizer patterns and edited four sentences. A person should read the slides aloud once more; a script cannot judge tone.
5. **Offline** (`verify.py offline`). With the network emulated as off, the page made no requests except itself and embedded data URIs; zero failed requests, zero exceptions, the Outfit font loaded, 6 of 6 images loaded, and all 9 renders were pixel-identical to the normal renders.
6. **PDF against HTML.** The PDF has 9 pages. I rendered each page with Windows' PDF renderer and compared it with the HTML render: mean difference about 2 of 255 and 0.15% to 0.58% of pixels differing by more than 60, which fits font and edge anti-aliasing. I looked at pages 3 and 4 by eye; pages 1, 2 and 5 to 9 were compared by number only. PowerPoint opened `deck.pptx` with 9 slides, 9 fade transitions and 9 sets of notes, and exported it to `deck/build/deck_from_pptx.pdf`.
7. **QR code.** Sampling the rendered slide 9 at every module centre matched the generated matrix in 1369 of 1369 positions. No QR reader was available to scan it, so a phone scan is still to do.

## Screenshots and data rules

- Demo mode only, cached validation studies. The captured page text and input values were checked before saving the masked file. Study IDs show the last 8 characters; the worklist screenshots show IDs that way natively. No CT slice appears. Nothing came from the internal-test or shifted sets in the app.
- Every sealed-set number comes from a saved file in `results/`. Queue numbers are marked as simulation with assumed values. Slides 4, 5 and the queue sketch on slide 7 carry "illustrative, not results".
- The deck does not say "supervised". Slide 8 reads "Reviewed by a biomedical engineer, who signed a letter of support".

## Not verified, or open

- I did not watch the animations play in a visible window. The checks above compare frames and animation state; timing and feel are untested. Please run the deck once through and time it. The configured pace is about 5 minutes (20 to 40 seconds per slide in `config.yaml`); I did not time a spoken run.
- The dataviz palette validator needs Node, which is not installed, so it was not run. Navy and teal on a white panel are distinguished by a second cue (filled and hollow markers, and direct labels), and contrast was judged by eye, not measured.
- The recommendation letter says the engineer "reviewed" the poster and the app and calls herself a biomedical engineering senior and IBM intern. The letter still contains template brackets and a phone number. Please fix those before judges see it, and confirm the slide 8 wording. Her name is not in the deck.
- I do not know whether the GitHub repository is public. If it is private, the QR code and link will not open for judges.
- The `frontend-design` skill was not available in this session. I followed `DESIGN_SYSTEM.md`.
- `deck.pptx` is picture-only. If you want editable text, that is a separate build.
- The 4x1 and 71x4 px frame differences on slides 7 and 8 were not traced to a cause.
