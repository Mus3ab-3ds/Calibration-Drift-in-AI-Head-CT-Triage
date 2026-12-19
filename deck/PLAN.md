# PLAN: 9-slide ISEF deck (4 to 5 minutes)

Status: built and checked (see REPORT.md). The three open questions were answered 1a, 2a, 3a; the app was run in demo mode only.

## Inputs read
- APP_SUMMARY.md, DESIGN_SYSTEM.md, config.yaml `design:`, reports/results_summary.md, reports/poster_numbers.csv, results/*.csv, the poster PDF text.
- **Missing:** `PROJECT_EVERYTHING.md` does not exist anywhere on C: or D:. `app/config.yaml` does not exist; the app uses the root `config.yaml`.
- Skills: `dataviz` and `humanizer` are available. `frontend-design` is not installed in this session; I follow DESIGN_SYSTEM.md instead.

## Folder layout (all new, nothing overwritten)
```
deck/
  index.html          self-contained deck (fonts and JS inline or in deck/assets)
  assets/             masked screenshots, fonts, poster art, QR code
  assets/raw/         unmasked 2x originals (never shared)
  deck.pdf  deck.pptx
  PLAN.md  DESIGN_TOKENS.md  NUMBERS.md  REPORT.md
  build/              Python build + check scripts
```
The older decks in `presentation/` stay untouched.

## Slides (one message each, about 30 s each)
1. **Title.** Title, Mohamed Khalifa and Magdy Mohamed, ENBM-13, poster header art, "Research prototype" pill.
2. **Problem.** A bleed waits behind normal scans in a first-come queue; AI reorders it, but was it checked on a new scanner? Research question in one line. Staged reveal.
3. **Method.** One pipeline diagram (DICOM → HU → 5 mm slabs → brain window → frozen ResNet50 → linear head × 3 seeds → top-10 mean → Platt → tier), plus split counts 367 / 79 / 78 / 175 (Toshiba vs other makers). Steps reveal left to right.
4. **The app (demo mode).** Real masked screenshot of a demo report card: score, probability, tier. Label "Illustrative, not results".
5. **Inside the app.** Worklist (AI order vs arrival order) and Queue lab screenshots, with what each one shows. Same label.
6. **Results 1: ranking and calibration.** Counting-up tiles AUC 0.816 and 0.767 with CIs; interval chart of the drop 0.049 [-0.082, 0.171] crossing zero; slope/ECE chart raw vs cross-fitted (0.709 → 0.956, 0.125 → 0.065). Seed SDs 0.005 and 0.006 as a footnote.
7. **Results 2: the queue.** Animated queue: same arrivals, FIFO order vs AI order. Then the H2 curve (P95 change vs AUC) drawing in, zero line, break-even about 0.60, FIFO baseline 61.6 min, -41.2 min at AUC 0.80. Tag "simulation with assumed values".
8. **Honest findings.** H1 not supported; H2 supported (simulation); H3 untestable; settings-only baseline 0.813 (the biggest lesson). Supervision by a biomedical engineer and the recommendation letter.
9. **Conclusion.** Three take-home lines, GitHub link + QR code, disclaimer.

## Animation plan
Counting-up tiles (slide 6), interval bars growing from the point estimate (6), H2 curve drawing in with a stroke-dash animation (7), queue tokens re-sorting FIFO → AI order (7), staged bullet reveals (2, 3, 8). All in plain CSS/JS, no library download. `prefers-reduced-motion`: everything shown in its final state, no motion. Each animation ends in a fixed final state so the PDF and reduced-motion views match.

## Build steps
1. Capture screenshots (after approval) at 2x from demo mode only, mask study IDs to last 8 characters, crop, save raw + masked, log tab names.
2. Write `deck/build/build_deck.py`: reads results CSVs and config tokens, writes `deck/index.html` (so numbers come from files, not typed by hand).
3. Speaker notes (N key), F fullscreen, arrows/space, print stylesheet (one slide per page, final states).
4. Humanizer pass on all copy and notes.
5. PDF: Edge headless `--print-to-pdf`. PPTX fallback: python-pptx with each slide as a full-bleed image of the final state plus editable notes and fade transitions; also exported to PDF through PowerPoint.
6. Verification 1-7 from the brief, results in REPORT.md.

## Open questions (asked in chat; answered 1a, 2a, 3a, so Edge over DevTools, repo home page with segno, no new sealed-set curves)
1. Screenshot tool: Playwright is not installed (no Node, no Python package, no browsers). Use the installed Edge through its DevTools port (the method the video capture already uses), or install Playwright?
2. Slide 9 link: the given URL is the repo's settings/access page, which visitors cannot open. Use the repo home page instead? A QR code needs a small Python package (`segno`) or a hand-written encoder.
3. Calibration curves: there are no saved reliability-curve points for the sealed sets in `results/`. Drawing curves would need a new calculation on sealed data.

Defaults I will use unless told otherwise: supervisor shown as "a biomedical engineer" with no name; `reports/results_summary.md` + `APP_SUMMARY.md` in place of PROJECT_EVERYTHING.md.
