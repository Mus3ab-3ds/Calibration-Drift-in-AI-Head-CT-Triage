# Design system: poster + report-card app (one look)

Source: the poster's own styles (teal/navy panels, Outfit headings, amber/red/blue tiers). The app must look like a small panel cut out of the poster. Change colours and fonts only. Do not change any wording rule, number, test or science file.

## 1. Look in one line
Pale blue-grey page, white panels with a teal border and rounded corners, a teal gradient title bar with white Outfit text, navy headings, and three tier colours that are identical to the poster's queue figure.

## 2. Colour tokens (hex)

| Token | Hex | Use |
|---|---|---|
| page-bg-1 / 2 / 3 | #EEF5F8 / #E1ECF2 / #DBE9F0 | Page background, 135° gradient |
| panel | #FFFFFF | Card and panel surface |
| panel-border | #1B7D97 | 3 px panel border (poster), 2 px in the app |
| panel-soft | #F4F9FB | Inner boxes, figure backgrounds |
| header-grad | #0B2A45 → #0F5A74 → #1B8AA6 | Title bar of each panel, white text |
| navy | #0B1B3A | Main title, large numbers, dark bars |
| text | #1C2B34 | Body text |
| text-2 | #26414F | Captions, secondary text |
| rule | #D9E6EC | Table lines |
| pill-bg / pill-border | #EAF6F9 / #0F5A74 | Pills and chips |
| table-head | #0F5A74 | Table header, white text |
| axis | #9FB4C0 | Light lines, outlines |
| note-bg / note-bar / note-text | #FFF6E2 / #F2A92F / #5A3D00 | Notes and the disclaimer |
| illustrative | #9A3412 | "Illustrative, not results" labels |

### Tier colours (same as the poster queue figure)

| Tier | Fill | Mark | Text on fill | Soft background | Tier text colour on white |
|---|---|---|---|---|---|
| Urgent | #C2381F | white ▲ | #FFFFFF | #FDECEA | #C2381F |
| Uncertain | #F2A92F | dark ◆ #1B1300 | #1B1300 | #FFF6E2 | #8A5200 |
| Routine | #2A6FA8 | white ● | #FFFFFF | #EAF2FA | #2A6FA8 |

Routine is now BLUE (it was green in the app). Do not use green for any tier.
Never use colour alone: word + shape + colour on every tier mark.

### Contrast (WCAG 2.x, measured): all text must be at least 4.5:1

| Pair | Ratio |
|---|---|
| Navy #0B1B3A on white | 17.04 |
| Body #1C2B34 on white | 14.54 |
| Caption #26414F on white | 10.76 |
| White on #0F5A74 | 7.68 |
| White on #1B7D97 | 4.74 |
| White on Urgent #C2381F | 5.41 |
| White on Routine #2A6FA8 | 5.33 |
| #1B1300 on Uncertain #F2A92F | 9.21 |
| Note text #5A3D00 on #FFF6E2 | 9.29 |
| Uncertain text #8A5200 on #FFF6E2 | 5.94 |
| Illustrative #9A3412 on white | 7.31 |
| Urgent #C2381F on soft #FDECEA | 4.73 |
| Routine #2A6FA8 on soft #EAF2FA | 4.72 |

Do NOT put white text on #F2A92F or #C9801A (3.19, fails). On amber use dark text #1B1300. For amber-coloured TEXT on white, use #8A5200 or #9A5B00 (5.43).
Re-run tests/check_contrast.py with these pairs and print the ratios.

## 3. Typography
- Headings, tier words, big numbers, pills: **Outfit Bold** (file Outfit-Bold.ttf, licence OFL, included). Put it in app/assets/fonts/ and load it with @font-face from the local file, so the app works offline.
- Body and labels: **Inter** if the laptop has it, otherwise the system sans-serif (Segoe UI on Windows). Do not download anything without asking me.
- Scale for the app (poster ratios): page title 30 px, panel title 22 px (white on teal bar), pill 18 px, tier word 34 px, score and probability 48 px, body 16 px, caption 14 px bold.
- Title and numbers navy #0B1B3A. Tabular numerals for score and probability.

## 4. Shapes and spacing
- Panel: white, 2 px #1B7D97 border, radius 26 px at poster scale, so 16 px in the app, shadow 0 6px 20px rgba(11,27,58,.10).
- Panel title bar: header-grad, white Outfit Bold, centred, 12 px padding, clipped to the panel radius.
- Pills (mode tag, "Live run"): fully rounded, 2 px #0F5A74 border, #EAF6F9 background, Outfit Bold, navy text.
- Tier mark: a rounded square (radius 5 of 26) filled with the tier colour holding the white or dark glyph: ● ◆ ▲. Same drawing as the poster legend.
- Notes and the disclaimer: #FFF6E2 box, 6 px #F2A92F left bar, text #5A3D00, radius 8.
- Table: header #0F5A74 white text, row lines #D9E6EC, even rows #F1F7FA.
- Spacing grid 8 px, gaps 16 px. No emoji, no animation, no extra gradients (only the page background and the title bar).

## 5. App layout (matches the poster panels)
1. Top bar: title "Calibration Drift: report card" in navy Outfit, a pill "Research prototype".
2. Disclaimer note (amber note style, ALWAYS visible): "Research prototype. Not a medical device. Not for patient care. A high score does not prove a bleed." Set `show_banner: true` again.
3. Panel "Study" (teal title bar): study ID, mode pill ("Demo, illustrative, not a result" or "Live run, illustrative, not a result"), origin note if any.
4. Panel "Triage tier": the big tier mark and word, with the one-line meaning, on the tier's soft background.
5. Two tiles inside "Scores": probability and score, navy 48 px.
6. Panel "Top 3 slabs": a small table in the table style.
7. Panel "Where this probability sits": a bar with the cutoffs 0.149 and 0.612, using the three tier colours as bar segments (blue, amber, red from left to right).
8. Collapsed "How to read this" box.
9. Footer strip: the poster's footer gradient (#0B2A45 → #0F5A74 → #0B2A45) with white text "Calibration Drift in AI Head-CT Triage" (no logos, no names unless I add them).

## 6. Keep matching the poster
- Any chart in the app or the poster uses the same tier colours, the same axis grey #9FB4C0 and the same Outfit/Inter fonts.
- Poster and app use the same words: Routine, Uncertain, Urgent; "score", "probability", "tier". Never "bleed detected".
- Put every colour in config.yaml under demo: (or a new design: section) as named tokens. Read them from there. No hex values typed inside code.
