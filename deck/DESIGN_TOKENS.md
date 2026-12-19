# Design tokens for the ISEF deck

Sources, in order of authority:
1. `config.yaml` → `design:` (lines 178-259). The app reads its colours from here. Note: the brief says `app/config.yaml`; that file does not exist. The app's config is the root `config.yaml`.
2. `DESIGN_SYSTEM.md`, which was taken from the poster's own styles.
3. The poster PDF (`ENBM-13.pdf`, 3969 × 3402 pt). The header band, ECG line, MoE seal and ISEF wordmark were already extracted to `presentation/assets/` by `presentation/extract_poster_assets.py`.

The deck uses only these tokens. No new colours.

## Colours

| Token | Hex | Deck use |
|---|---|---|
| page_bg_1 / 2 / 3 | #EEF5F8 / #E1ECF2 / #DBE9F0 | Slide background, 135° gradient |
| panel | #FFFFFF | Panels and chart cards |
| panel_border | #1B7D97 | 2 px panel border |
| panel_soft | #F4F9FB | Inner boxes, chart plot area |
| header_1 → header_2 → header_3 | #0B2A45 → #0F5A74 → #1B8AA6 | Panel title bars (90°), white text kept in the middle 60% |
| footer gradient | #0B2A45 → #0F5A74 → #0B2A45 | Footer strip on every slide |
| navy | #0B1B3A | Slide titles, big numbers |
| text | #1C2B34 | Body text |
| text_2 | #26414F | Captions, axis labels |
| rule | #D9E6EC | Grid lines, table lines |
| pill_bg / pill_border | #EAF6F9 / #0F5A74 | Pills ("Research prototype", "simulation") |
| table_head | #0F5A74 | Table header, white text |
| table_even_row | #F1F7FA | Even table rows |
| axis | #9FB4C0 | Chart axes |
| note_bg / note_bar / note_text | #FFF6E2 / #F2A92F / #5A3D00 | Disclaimer and caveat notes |
| illustrative | #9A3412 | "Illustrative, not results" and "Post-hoc, exploratory" labels |
| on_dark | #FFFFFF | Text on title bars and footer |

### Tier colours (poster queue figure)

| Tier | Fill | Glyph | Soft | Text on white |
|---|---|---|---|---|
| Routine | #2A6FA8 | ● #FFFFFF | #EAF2FA | #2A6FA8 |
| Uncertain | #F2A92F | ◆ #1B1300 | #FFF6E2 | #8A5200 |
| Urgent | #C2381F | ▲ #FFFFFF | #FDECEA | #C2381F |

Rules carried over: no green anywhere; never colour alone (word + shape + colour); no white text on amber.

### Chart series (deck charts)
Charts reuse existing tokens; no new hues:
- Internal test (Toshiba): navy #0B1B3A
- Shifted set (other makers): panel_border #1B7D97 (teal), with a hollow marker or dashed line as a second cue. Red and amber are not used for data series, because in this project they mean tiers.
- FIFO line: axis grey #9FB4C0 dashed. AI ordering: navy.
- Reference lines (ideal calibration, zero change): axis grey.

## Fonts

| Role | Font | File |
|---|---|---|
| Headings, big numbers, pills, tier words | Outfit Bold | `app/assets/fonts/Outfit-Bold.ttf` (OFL, licence beside it) → copied to `deck/assets/fonts/` |
| Body, labels | Inter if installed, else Segoe UI, system-ui, Arial | System fonts only (Inter is not on this laptop) |
| Tier glyphs ▲ ◆ ● | Segoe UI Symbol | System |

Numbers use `font-variant-numeric: tabular-nums`.

## Sizes (app scale, from `design.sizes_px`)
page_title 30, panel_title 22, pill 18, tier_word 34, number 48, body 16, caption 14.
Deck scale (1920 × 1080 slide): multiply by 1.6 → title 48, panel title 35, body 26, caption 22, big number 77. The slide is laid out at 1920 × 1080 and scaled as one unit, so ratios stay fixed at 1280 × 720.

## Shapes and spacing (from `design.shape`)
- Panel: 2 px #1B7D97 border, radius 16 px (deck: 26 px, the poster value), shadow `0 6px 20px rgba(11,27,58,0.10)`.
- Title bar padding 12 px. Pill border 2 px, fully rounded.
- Note: 6 px #F2A92F left bar, radius 8.
- Tier mark radius ratio 0.1923 (5 of 26).
- Grid 8 px, gap 16 px (deck: 24 / 32 px at slide scale).

## Disclaimer style
Amber note box: "Research prototype. Not a medical device. Not for patient care." Labels "Illustrative, not results" and "Post-hoc, exploratory" in #9A3412.
