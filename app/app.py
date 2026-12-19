"""Local demo app: one study -> one report card (score, probability, tier).

Research prototype for the exhibition. It adds no new results and runs offline on this laptop only.
The card is built from fixed sentences and saved numbers. No generated text, no heatmaps.
Look: the poster's design system (DESIGN_SYSTEM.md). Every colour, font and size is read from
config.yaml (design:), so no colour is typed in this file.
Run:  python app/app.py     then open http://127.0.0.1:7860
"""
import base64
import html
import os
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "app"), str(ROOT / ".pydeps")]  # this Python does not add the script's own folder
sys.path.append(str(ROOT / ".pydeps_app"))  # Gradio lives here; project packages above win

from infer_study import CFG, pick_demo_studies, score_demo_study
import worklist as wl
import charts
import queue_lab as ql
import scanner_info

# Gradio keeps uploaded files in this folder (outside the repo). Set before gradio is imported.
UPLOAD_TMP = Path(CFG["demo"]["upload"]["temp_dir"])
os.environ["GRADIO_TEMP_DIR"] = str(UPLOAD_TMP / "gradio")

D = CFG["demo"]
G = CFG["design"]          # design tokens
C = G["colors"]
T = G["tiers"]
S = G["shape"]
PX = G["sizes_px"]
TXT = G["text"]
LETTERS = "ABCDEFGH"


def gradient(name):
    """CSS gradient from the named stops in config.yaml."""
    g = G["gradients"][name]
    return f"linear-gradient({g['angle_deg']}deg, {', '.join(C[s] for s in g['stops'])})"


def font_face():
    """Outfit Bold from the local file, embedded so it works offline (no web font request)."""
    font = ROOT / G["fonts"]["heading_file"]
    if not font.exists():  # missing font: fall back to system fonts rather than failing
        return ""
    data = base64.b64encode(font.read_bytes()).decode()
    return (f"@font-face {{ font-family: '{G['fonts']['heading_family']}'; font-weight: 700; font-style: normal;"
            f" src: url(data:font/ttf;base64,{data}) format('truetype'); }}")


def stack(fonts):
    return ", ".join(f'"{f}"' if " " in f else f for f in fonts)


HEAD = f"'{G['fonts']['heading_family']}', {stack(G['fonts']['symbol_stack'])}"
BODY = stack(G["fonts"]["body_stack"])
SYMBOL = stack(G["fonts"]["symbol_stack"])
TITLE_PAD = (1 - S["title_text_span"]) / 2 * 100  # side padding (%) that keeps title text in the middle span

# Poster look. Values come from config.yaml (design:). The grid is 8 px, gaps 16 px.
CSS = font_face() + f"""
.cd {{ font-family: {BODY}; color: {C['text']}; font-size: {PX['body']}px; line-height: 1.5; max-width: {D['screenshot']['card_width']}px;
      margin: 0 auto; display: grid; gap: {S['gap_px']}px; }}
.cd * {{ box-sizing: border-box; }}
.cd-top {{ display: flex; align-items: center; gap: {S['gap_px']}px; flex-wrap: wrap; }}
.cd-title {{ font-family: {HEAD}; font-weight: 700; font-size: {PX['page_title']}px; color: {C['navy']}; margin: 0; line-height: 1.2; }}
.cd-pill {{ display: inline-block; font-family: {HEAD}; font-weight: 700; font-size: {PX['pill']}px; color: {C['navy']};
           background: {C['pill_bg']}; border: {S['pill_border_px']}px solid {C['pill_border']}; border-radius: 999px;
           padding: 2px {S['gap_px']}px; line-height: 1.4; }}
.cd-pill-sm {{ font-size: {PX['caption']}px; padding: 0 {S['grid_px'] + 4}px; }}
.cd-chip {{ max-width: 100%; white-space: normal; overflow-wrap: anywhere; border-radius: {S['note_radius_px']}px; }}
.cd-illus {{ font-family: {HEAD}; font-weight: 700; font-size: {PX['pill']}px; color: {C['illustrative']}; }}
.cd-sub {{ color: {C['text_2']}; margin: 0; }}
.cd-note {{ background: {C['note_bg']}; color: {C['note_text']}; border-left: {S['note_bar_px']}px solid {C['note_bar']};
           border-radius: {S['note_radius_px']}px; padding: {S['grid_px'] + 4}px {S['gap_px']}px; font-weight: 600; }}
.cd-panel {{ background: {C['panel']}; border: {S['panel_border_px']}px solid {C['panel_border']}; border-radius: {S['panel_radius_px']}px;
            box-shadow: {S['panel_shadow']}; overflow: hidden; }}
.cd-bar-title {{ background: {gradient('header')}; color: {C['on_dark']}; font-family: {HEAD}; font-weight: 700;
                font-size: {PX['panel_title']}px; text-align: center; padding: {S['title_bar_padding_px']}px {TITLE_PAD:.0f}%; line-height: 1.3; }}
.cd-body {{ padding: {S['gap_px']}px; display: grid; gap: {S['grid_px'] + 4}px; }}
.cd-cap {{ font-size: {PX['caption']}px; font-weight: 700; color: {C['text_2']}; }}
.cd-id {{ overflow-wrap: anywhere; font-weight: 600; color: {C['text']}; }}
.cd-tierbox {{ border-radius: {S['note_radius_px']}px; padding: {S['gap_px']}px; display: flex; align-items: center; gap: {S['gap_px']}px; }}
.cd-mark {{ display: inline-flex; align-items: center; justify-content: center; flex: none; font-family: {SYMBOL}; line-height: 1; }}
.cd-mark-lg {{ width: {S['tier_mark_px']}px; height: {S['tier_mark_px']}px; border-radius: {S['tier_mark_px'] * S['tier_mark_radius_ratio']:.1f}px;
              font-size: {S['tier_mark_px'] // 2}px; }}
.cd-mark-sm {{ width: {S['small_mark_px']}px; height: {S['small_mark_px']}px; border-radius: {S['small_mark_px'] * S['tier_mark_radius_ratio']:.1f}px;
              font-size: {S['small_mark_px'] // 2 + 1}px; vertical-align: middle; }}
.cd-tier-word {{ font-family: {HEAD}; font-weight: 700; font-size: {PX['tier_word']}px; line-height: 1.1; }}
.cd-tier-line {{ font-weight: 600; }}
.cd-tierbox > div, .cd-tierbox > div > div, .cd-warn li {{ color: inherit !important; }}  /* keep the tier colour over Gradio's default text colour */
.fd-say {{ margin: 0; font-weight: 600; color: {C['navy']}; }}
.cd-cols, .cd-col {{ display: grid; gap: {S['gap_px']}px; align-items: start; }}
.cd-tiles {{ display: grid; grid-template-columns: 1fr 1fr; gap: {S['gap_px']}px; }}
.cd-tile {{ background: {C['panel_soft']}; border: 1px solid {C['rule']}; border-radius: {S['note_radius_px']}px; padding: {S['gap_px']}px; }}
.cd-num {{ font-family: {HEAD}; font-weight: 700; font-size: {PX['number']}px; line-height: 1.1; color: {C['navy']};
          font-variant-numeric: tabular-nums; font-feature-settings: "tnum"; }}
.cd-small {{ font-size: {PX['caption']}px; color: {C['text_2']}; }}
.cd table {{ border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }}
.cd th {{ background: {C['table_head']}; color: {C['on_dark']}; text-align: left; font-size: {PX['caption']}px; padding: {S['grid_px']}px; }}
.cd td {{ padding: {S['grid_px']}px; border-bottom: 1px solid {C['rule']}; color: {C['text']}; }}
.cd tr:nth-child(even) td {{ background: {C['table_even_row']}; }}
.cd-warn {{ margin: 0; padding-left: {S['gap_px']}px; color: {C['note_text']}; }}
.cd-ptr {{ position: relative; height: {S['gap_px'] + S['grid_px']}px; }}
.cd-ptr > span {{ position: absolute; bottom: 0; font-size: {PX['caption']}px; font-weight: 700; white-space: nowrap; color: {C['navy']}; }}
.cd-scale {{ position: relative; height: {S['bar_height_px']}px; border: 1px solid {C['axis']}; border-radius: {S['note_radius_px']}px; overflow: hidden; display: flex; }}
.cd-zone {{ height: 100%; }}
.cd-pmark {{ position: absolute; top: 0; bottom: 0; width: {S['bar_marker_px']}px; margin-left: -{S['bar_marker_px'] // 2}px;
            background: {C['navy']}; outline: 2px solid {C['on_dark']}; }}
.cd-axis {{ position: relative; height: {S['gap_px'] * 3}px; }}
.cd-axis > span {{ position: absolute; top: 0; transform: translateX(-50%); font-size: {PX['caption']}px; font-weight: 700; white-space: nowrap; color: {C['navy']}; }}
.cd-axis > .cd-zl {{ top: {S['gap_px'] + S['grid_px']}px; }}
.cd details {{ background: {C['panel']}; border: {S['panel_border_px']}px solid {C['panel_border']}; border-radius: {S['panel_radius_px']}px;
              padding: {S['gap_px']}px; box-shadow: {S['panel_shadow']}; }}
.cd summary {{ cursor: pointer; color: {C['navy']}; font-family: {HEAD}; font-weight: 700; }}
.cd details p {{ margin: {S['gap_px']}px 0 0; color: {C['text']}; }}
.cd-footer {{ background: {gradient('footer')}; color: {C['on_dark']}; font-family: {HEAD}; font-weight: 700; text-align: center;
             padding: {S['title_bar_padding_px']}px {S['gap_px']}px; border-radius: {S['note_radius_px']}px; }}
.ch-legend {{ display: flex; gap: {S['gap_px']}px; flex-wrap: wrap; font-size: {PX['caption']}px; font-weight: 700; color: {C['text_2']}; }}
.ch-key {{ display: inline-flex; align-items: center; gap: {S['grid_px']}px; }}
.ch-swatch {{ display: inline-block; width: {G['chart']['swatch_px']}px; height: {G['chart']['swatch_px']}px; flex: none; }}
.wl-head {{ display: flex; gap: {S['grid_px']}px; flex-wrap: wrap; align-items: center; }}
.wl-view {{ font-family: {HEAD}; font-weight: 700; color: {C['navy']}; }}
.wl table td {{ vertical-align: middle; }}
.wl tr[data-uid] {{ cursor: pointer; }}
.wl tr[data-uid]:hover td {{ background: {C['pill_bg']}; }}
.wl tr[data-uid]:focus-visible {{ outline: 3px solid {C['navy']}; outline-offset: -3px; }}
.wl tr.wl-sel td {{ background: {C['pill_bg']}; box-shadow: inset 0 -2px 0 {C['pill_border']}; }}
.wl .wl-id {{ font-variant-numeric: tabular-nums; font-weight: 600; color: {C['text']}; }}
.wl .wl-p {{ font-family: {HEAD}; font-weight: 700; color: {C['navy']}; font-variant-numeric: tabular-nums; font-feature-settings: "tnum"; }}
.wl .wl-tier {{ font-weight: 700; white-space: nowrap; }}
.wl .wl-rownote {{ display: block; font-size: {PX['caption']}px; color: {C['note_text']}; font-weight: 600; }}
.wl .wl-new {{ margin-left: {S['grid_px']}px; }}
@media (max-width: 520px) {{ .cd-tiles {{ grid-template-columns: 1fr; }} .cd-tierbox {{ flex-wrap: wrap; }} }}
"""


def panel(title, body):
    """A poster panel: white, teal border, gradient title bar."""
    return f'<section class="cd-panel"><div class="cd-bar-title">{html.escape(title)}</div><div class="cd-body">{body}</div></section>'


def tier_mark(name, size="lg"):
    """Rounded square in the tier colour holding the tier shape. Always shown next to the tier word."""
    t = T[name]
    return f'<span class="cd-mark cd-mark-{size}" style="background:{t["fill"]};color:{t["glyph"]}" aria-hidden="true">{D["tiers"][name]["shape"]}</span>'


def banner_html():
    """Disclaimer note, always at the top of the page when show_banner is true."""
    if not D["show_banner"]:
        return ""
    return f'<div class="cd-note" role="note">{html.escape(D["banner"])}</div>'


def top_html():
    """Top bar, then the disclaimer note (design system section 5, items 1 and 2)."""
    return (f'<div class="cd"><div class="cd-top"><h1 class="cd-title">{html.escape(TXT["page_title"])}</h1>'
            f'<span class="cd-pill">{html.escape(TXT["top_pill"])}</span></div>{banner_html()}'
            '<p class="cd-sub">Demo mode shows saved validation studies. Live mode scores a DICOM folder on this laptop. '
            'Both only show the output format.</p></div>')


def footer_html():
    return f'<div class="cd"><div class="cd-footer">{html.escape(TXT["footer"])}</div></div>'


def bar_html(card):
    """Probability on a 0-1 bar with the two cutoffs. Segments in the tier colours; every zone has word + shape."""
    lo, hi, p = card["t_low"], card["t_high"], card["probability"]
    zones = [("Routine", 0.0, lo), ("Uncertain", lo, hi), ("Urgent", hi, 1.0)]
    bar = "".join(f'<div class="cd-zone" style="width:{(b - a) * 100:.2f}%;background:{T[n]["fill"]}"></div>' for n, a, b in zones)
    labels = "".join(f'<span class="cd-zl" style="left:{(a + b) * 50:.2f}%;color:{T[n]["text"]}">{tier_mark(n, "sm")}&nbsp;{n}</span>'
                     for n, a, b in zones)
    ticks = f'<span style="left:{lo * 100:.2f}%">{lo:.3f}</span><span style="left:{hi * 100:.2f}%">{hi:.3f}</span>'
    side = f"right:{(1 - p) * 100:.2f}%" if p > 0.5 else f"left:{p * 100:.2f}%"  # keep the label inside at both ends
    return (f'<div class="cd-ptr"><span style="{side}">This study: {p:.2f}</span></div>'
            f'<div class="cd-scale" role="img" aria-label="Probability {p:.2f}. Cutoffs {lo:.3f} and {hi:.3f}. Tier {card["tier"]}.">'
            f'{bar}<div class="cd-pmark" style="left:{p * 100:.2f}%"></div></div>'
            f'<div class="cd-axis">{ticks}{labels}</div>')


def card_html(card, with_banner=True):
    """The report card as poster panels. Every sentence is fixed; only the numbers change."""
    t = T[card["tier"]]
    rows = "".join(f'<tr><td>{i}</td><td>{s["slab_index"]}</td><td>{s["z_mm"]:.1f}</td><td>{s["slab_score"]:.2f}</td></tr>'
                   for i, s in enumerate(card["top_slabs"], 1))
    warn = "".join(f"<li>{html.escape(w)}</li>" for w in card["warnings"])
    warn = f'<ul class="cd-warn">{warn}</ul>' if warn else ""
    # Live mode only: a fixed note saying where the study sits in data/splits.csv.
    origin = f'<div class="cd-note cd-origin" role="note">{html.escape(card["origin_note"])}</div>' if card.get("origin_note") else ""
    # Scanner chip (live and demo cards): plain header facts, not used for the score or the tier.
    sc = card.get("scanner")
    scanner = (f'<div class="cd-cap">{html.escape(sc.get("label", D["scanner"]["label"]))}</div>'
               f'<div><span class="cd-pill cd-pill-sm cd-chip">{html.escape(sc["chip"])}</span></div>'
               f'<div class="cd-small">{html.escape(sc["status"])}</div>') if sc else ""
    names = TXT["panels"]
    study = (f'<div class="cd-cap">Study ID</div><div class="cd-id">{html.escape(card["study_uid"])}</div>'
             f'<div><span class="cd-pill cd-pill-sm">{html.escape(card.get("mode_note", D["demo_note"]))}</span></div>{scanner}{origin}')
    tier = (f'<div class="cd-tierbox" style="background:{t["soft"]};color:{t["text"]}">{tier_mark(card["tier"])}'
            f'<div><div class="cd-tier-word">{card["tier"]}</div>'
            f'<div class="cd-tier-line">{html.escape(D["tiers"][card["tier"]]["sentence"])}</div></div></div>')
    scores = ('<div class="cd-tiles">'
              f'<div class="cd-tile"><div class="cd-cap">Calibrated probability</div><div class="cd-num">{card["probability"]:.2f}</div>'
              '<div class="cd-small">Platt scaling, fitted on validation data</div></div>'
              f'<div class="cd-tile"><div class="cd-cap">Score</div><div class="cd-num">{card["score"]:.2f}</div>'
              f'<div class="cd-small">Averaged logit of 3 heads, mean of top {card["k"]} slabs</div></div></div>')
    slabs = ('<table><tr><th>Rank</th><th>Slab index</th><th>z-position (mm)</th><th>Slab score</th></tr>'
             f'{rows}</table><div class="cd-small">Slabs used: {card["n_slabs_used"]} of {card["n_slabs_total"]}</div>{warn}')
    note = f'<div class="cd-note" role="note">{html.escape(D["banner"])}</div>' if with_banner and D["show_banner"] else ""
    profile = panel(names['profile'], charts.slab_profile(card)) if card.get('slab_profile') else ''
    # Two columns on a wide screen (facts left, graphs right), one column otherwise: see layout_style().
    return f"""<div class="cd cd-card2" aria-live="polite">{note}
<div class="cd-cols"><div class="cd-col">
{panel(names['study'], study)}
{panel(names['tier'], tier)}
{panel(names['scores'], scores)}
{panel(names['slabs'].format(n=len(card['top_slabs'])), slabs)}
</div><div class="cd-col">
{profile}
{panel(names['context'], charts.score_context(card, validation_probabilities()))}
{panel(names['bar'], bar_html(card))}
</div></div>
<details><summary>How to read this</summary>
  <p><b>Score.</b> The model's raw output for the study. Higher means the model ranks the study higher. It has no unit.</p>
  <p><b>Probability.</b> The score after calibration on validation data. It describes groups of studies: across validation
    studies with a probability near 0.80, about 8 in 10 carried the dataset's hemorrhage label. It can be wrong for any one study,
    and it was calibrated on one scanner group only.</p>
  <p><b>Tier.</b> The two cutoffs came from validation data and were fixed before use. Routine is below {card['t_low']:.3f}:
    95% of validation studies with the hemorrhage label were at or above it. Urgent is at or above {card['t_high']:.3f}:
    90% of validation studies with the normal label were below it. Uncertain is everything between.</p>
  <p><b>Top slabs and slab profile.</b> Each slab (a 5 mm layer of the scan) gets its own slab score. The study score is the mean
    of the highest {card['k']}. The profile shows every slab's score in order along the scan. It shows which slabs drove the score,
    not where anything is.</p>
</details></div>"""


def ci3(text):
    """'0.816 [0.707, 0.919]' -> (0.816, 0.707, 0.919), as saved in results/."""
    import re
    a = [float(x) for x in re.findall(r"-?\d+\.\d+|-?\d+", str(text))]
    return a[0], a[1], a[2]


@lru_cache(maxsize=1)
def findings_html():
    """Findings tab: the project's results as graphs, read only from saved files in results/ (sealed sets: aggregate numbers only).
    The reliability diagram uses the validation set only, because no per-bin data was saved for the sealed sets."""
    import numpy as np
    import pandas as pd
    R = ROOT / CFG["paths"]["results"]
    h = pd.read_csv(R / "sealed_headline.csv").set_index("set")
    h1 = pd.read_csv(R / "sealed_h1.csv").set_index("quantity").estimate
    cal = pd.read_csv(R / "sealed_shift_calibration.csv").set_index("scores")
    base = pd.read_csv(R / "sealed_baseline.csv").set_index("quantity").estimate
    h3 = pd.read_csv(R / "h3_main.csv").iloc[0]
    teal, amber, blue, red = C["table_head"], T["Uncertain"]["text"], T["Routine"]["fill"], T["Urgent"]["fill"]

    def src(*files):
        return f'<div class="cd-small">Source: {", ".join(f"<code>results/{f}</code>" for f in files)}</div>'

    def said(text):
        return f'<p class="fd-say">{html.escape(text)}</p>'

    ai, si = ci3(h.loc["internal", "auc"]), ci3(h.loc["shifted", "auc"])
    drop = ci3(h1["AUC drop (internal - shifted)"])
    p1 = panel("Ranking held on other scanners (H1)", charts.forest(
        [(f"Toshiba ({h.loc['internal', 'studies']})", *ai, teal), (f"Other makers ({h.loc['shifted', 'studies']})", *si, amber)],
        (0.5, 1.0), (0.5, 0.6, 0.7, 0.8, 0.9, 1.0), "AUC (0.5 guessing, 1 perfect); bar = 95% CI",
        f"AUC {ai[0]:.3f} internal and {si[0]:.3f} shifted, with 95% intervals")
        + said(f"AUC drop {drop[0]:.3f} [{drop[1]:.3f}, {drop[2]:.3f}] includes 0, and calibration did not get worse: H1 not supported.")
        + src("sealed_headline.csv", "sealed_h1.csv"))
    ei, er = ci3(h.loc["internal", "ece"]), ci3(cal.loc["raw (validation Platt)", "ece"])
    ex = ci3(cal.loc["cross-fitted Platt on shifted", "ece"])
    sr, sx = ci3(cal.loc["raw (validation Platt)", "slope"])[0], ci3(cal.loc["cross-fitted Platt on shifted", "slope"])[0]
    p2 = panel("Calibration and the cross-fitted repair", charts.forest(
        [("Toshiba", *ei, teal), ("Other, raw", *er, amber), ("Other, refit", *ex, blue)],
        (0, 0.3), (0, 0.1, 0.2, 0.3), "ECE: gap between stated % and real share (0 is ideal)",
        f"ECE {ei[0]:.3f} internal, {er[0]:.3f} shifted raw, {ex[0]:.3f} shifted after cross-fitted Platt scaling")
        + said(f"Refitting on the new scanners (cross-fitted) lowered ECE to {ex[0]:.3f} and moved the slope from {sr:.3f} to {sx:.3f} (1 is ideal). "
               "It needs labelled scans from the new site.")
        + src("sealed_headline.csv", "sealed_shift_calibration.csv"))
    meta, pooled, diff = ci3(base["Metadata baseline AUC (internal test)"]), ci3(base["Pooled within-group AUC"]), ci3(base["Difference (image - baseline)"])
    p3 = panel("A model that never saw an image did as well", charts.forest(
        [("Image model", *ai, teal), ("Settings only", *meta, red), ("Same settings only", *pooled, amber)],
        (0.5, 1.0), (0.5, 0.6, 0.7, 0.8, 0.9, 1.0), "AUC on the internal test",
        f"Image model AUC {ai[0]:.3f}, settings-only model {meta[0]:.3f}, image model within the same settings {pooled[0]:.3f}")
        + said(f"Image minus settings-only: {diff[0]:.3f} [{diff[1]:.3f}, {diff[2]:.3f}]. Not shown to beat scan settings alone.")
        + src("sealed_baseline.csv", "sealed_headline.csv"))
    cur, _ = ql.curve(ql.SIM["main_utilization"], ql.SIM["default_readers"], ql.SIM["default_prevalence"], ql.SIM["read_time_median_min"])
    be = ql.break_even(cur)
    p4 = panel("AI order helps only above a break-even AUC (H2)",
               f'<div><span class="cd-illus">{html.escape(D["queue_lab"]["label"])}</span></div>'
               + charts.queue_lab(cur, be, None, si[0], ai[0])
               + said(f"Main setting: break-even AUC {be:.2f}. This model's AUC is above it. H2 supported, in simulation.")
               + src("h2_sweep.csv"))
    p5 = panel("Recalibration did not speed up bleeds (H3)",
               f'<div><span class="cd-illus">{html.escape(D["queue_lab"]["label"])}</span></div>'
               + charts.bars([("B0 internal", float(h3.B0), teal), ("B1 shifted", float(h3.B1), T["Uncertain"]["fill"]),
                              ("B2 recalibrated", float(h3.B2), blue)], max(30.0, float(max(h3.B0, h3.B1, h3.B2)) * 1.2),
                             "bleed P95 wait saved (min)", f"Minutes saved: B0 {h3.B0:.1f}, B1 {h3.B1:.1f}, B2 {h3.B2:.1f}")
               + said(f"No clear loss to the shift (L = {h3.L:.1f} [{h3.L_ci_low:.1f}, {h3.L_ci_high:.1f}] min), so H3 is untestable.")
               + src("h3_main.csv"))
    from infer_study import saved_validation_scores
    v = saved_validation_scores()
    edges = np.linspace(0, 1, G["chart"]["reliability_bins"] + 1)
    idx = np.clip(np.digitize(v.saved_probability, edges) - 1, 0, len(edges) - 2)
    bins = [(float(v.saved_probability[idx == b].mean()), float(v.hemorrhage[idx == b].mean()), int((idx == b).sum()))
            for b in range(len(edges) - 1) if (idx == b).any()]
    p6 = panel("Calibration check on the validation set", charts.reliability(bins, f"Reliability diagram, {len(v)} validation studies")
               + said(f"{len(v)} validation studies, the set Platt scaling was fitted on: a check, not a result. "
                      "No per-bin data was saved for the sealed test sets.")
               + '<div class="cd-small">Source: <code>outputs/logits_val_seed*.csv</code>, <code>outputs/platt.json</code></div>')
    head = ('<div class="cd-note" role="note">Saved results only. The sealed test sets appear only as the aggregate numbers saved in '
            '<code>results/</code>; no study from them is shown or scored here.</div>')
    return (f'<div class="cd cd-card2">{head}<div class="cd-cols"><div class="cd-col">{p1}{p2}{p6}</div>'
            f'<div class="cd-col">{p3}{p4}{p5}</div></div></div>')


@lru_cache(maxsize=1)
def validation_probabilities():
    """Calibrated probabilities of the validation studies, from the saved validation logits (validation only, no labels used)."""
    from infer_study import saved_validation_scores
    return tuple(float(p) for p in saved_validation_scores().saved_probability)


def picture_page(subtitle, cards, width):
    """A standalone page for the card pictures: top bar, disclaimer, cards side by side, footer."""
    cells = "".join(f'<div style="width:{D["screenshot"]["card_width"]}px">{c}</div>' for c in cards)
    pad = S["gap_px"] * 2
    return (f'<!doctype html><meta charset="utf-8"><style>{CSS}'
            f'body{{margin:0;padding:{pad}px;background:{gradient("page")};min-height:100vh;font-family:{BODY}}}</style>'
            f'<div style="width:{width - 2 * pad}px;display:grid;gap:{S["gap_px"]}px">'
            f'<div class="cd" style="max-width:none;margin:0"><div class="cd-top"><h1 class="cd-title">{html.escape(TXT["page_title"])}</h1>'
            f'<span class="cd-pill">{html.escape(TXT["top_pill"])}</span><span class="cd-illus">{html.escape(TXT["picture_label"])}</span></div>'
            f'{banner_html()}<p class="cd-sub">{html.escape(subtitle)}</p></div>'
            f'<div style="display:flex;gap:{pad}px;align-items:flex-start">{cells}</div>'
            f'<div class="cd" style="max-width:none;margin:0"><div class="cd-footer">{html.escape(TXT["footer"])}</div></div></div>')


def short_id(uid):
    return "..." + uid[-8:]


def worklist_html(queue, view_name="sorted", new_uid=None, selected=None):
    """The queue as a table. No dataset label, no wait times. Rows are clickable in the app."""
    lo, hi = wl.cutoff_values()
    active = ("Sorted by calibrated probability, highest first (on the full value; 2 decimals shown)" if view_name == "sorted"
              else "FIFO view: arrival order, first in first out")
    rows = []
    for r in wl.view(queue, view_name):
        t = T[r["tier"]]
        note = f'<span class="wl-rownote">{html.escape(r["note"])}</span>' if r["note"] else ""
        new = '<span class="cd-pill cd-pill-sm wl-new">just added</span>' if r["study_uid"] == new_uid else ""
        sel = ' class="wl-sel"' if r["study_uid"] == selected else ""
        label = f'Arrival {r["arrival"]}, tier {r["tier"]}, probability {r["probability"]:.2f}, {r["source"]}. Press Enter to open its report card.'
        rows.append(f'<tr data-uid="{html.escape(r["study_uid"])}" tabindex="0" role="button" aria-label="{html.escape(label)}"{sel}><td>{r["arrival"]}</td>'
                    f'<td><span class="wl-id" title="{html.escape(r["study_uid"])}">{short_id(r["study_uid"])}</span>{new}{note}</td>'
                    f'<td><span class="wl-tier" style="color:{t["text"]}">{tier_mark(r["tier"], "sm")}&nbsp;{r["tier"]}</span></td>'
                    f'<td class="wl-p">{r["probability"]:.2f}</td><td><span class="cd-pill cd-pill-sm">{html.escape(r["source"])}</span></td></tr>')
    head = (f'<div class="wl-head"><span class="cd-illus">{html.escape(D["worklist"]["label"])}</span></div>'
            f'<div class="wl-head"><span class="cd-pill">Active view</span><span class="wl-view">{active}</span></div>'
            f'<div class="cd-small">Tier cutoffs from validation data: Routine below {lo:.3f}, Urgent at or above {hi:.3f}. '
            f'{len(queue)} of {D["worklist"]["cap"]} studies. No wait times are shown: those come from the queue simulation, not this demo.</div>')
    table = ('<table><tr><th>Arrival</th><th>Study ID</th><th>Tier</th><th>Probability</th><th>Source</th></tr>'
             + "".join(rows) + '</table><div class="cd-small">Click a row to open its report card.</div>')
    return f'<div class="cd wl">{panel("Worklist", head + table)}</div>'


def worklist_card(queue, uid):
    """Full report card for a queue row (same card as demo and live mode)."""
    for r in queue:
        if r["study_uid"] == uid:
            return card_html(r["card"], with_banner=False)
    return message_html("Click a row in the worklist to open its report card.")


def model_auc_range():
    """This model's saved test AUCs (shifted, internal) from results/sealed_headline.csv: aggregate numbers only."""
    import pandas as pd
    h = pd.read_csv(ROOT / CFG["paths"]["results"] / "sealed_headline.csv").set_index("set").auc
    first = lambda s: float(str(s).split()[0])
    return first(h["shifted"]), first(h["internal"])


def lab_html(util, readers, median, prev_pct, auc, progress=None):
    """Queue lab result: the chart, the read-out at the chosen AUC, and where the numbers come from."""
    prev = prev_pct / 100
    cur, source = ql.curve(util, readers, prev, median, progress)
    be = ql.break_even(cur)
    pt = ql.point(util, readers, prev, median, auc, cur)
    lo, hi = model_auc_range()
    ai_p95 = pt["fifo_bleed_p95"] + pt["mean_diff"]
    src = ("Saved project result (results/h2_sweep.csv): this setting was simulated in the preregistered sweep."
           if source == "saved" else
           "Live run of the project's simulator (same seeds, 2,000 arrivals x 50 paired seeds). Exploration, not a preregistered result.")
    be_txt = f"{be:.2f}" if be == be else "none in 0.50 to 0.99"
    tiles = ('<div class="cd-tiles">'
             f'<div class="cd-tile"><div class="cd-cap">At AUC {pt["auc"]:.2f}: bleed P95 wait</div><div class="cd-num">{ai_p95:.0f} min</div>'
             f'<div class="cd-small">AI order, against {pt["fifo_bleed_p95"]:.0f} min with FIFO</div></div>'
             f'<div class="cd-tile"><div class="cd-cap">Break-even AUC for this setting</div><div class="cd-num">{be_txt}</div>'
             '<div class="cd-small">Lowest AUC from which AI order beats FIFO (paired 95% CI below 0)</div></div></div>'
             f'<div class="cd-small"><b>Change vs FIFO at AUC {pt["auc"]:.2f}:</b> {pt["mean_diff"]:+.1f} min, 95% CI [{pt["ci_low"]:.1f}, {pt["ci_high"]:.1f}]. '
             f'{ql.verdict(pt)}.</div>')
    tag = f'<div><span class="cd-illus">{html.escape(D["queue_lab"]["label"])}</span></div>'
    note = f'<div class="cd-note" role="note">{html.escape(src)}</div>'
    setting = (f'<div class="cd-small">Setting: utilization {util:.2f}, {int(readers)} reader(s), median read {median:g} min, '
               f'{prev_pct:g}% bleeds. All are assumptions, not hospital measurements.</div>')
    return f'<div class="cd" aria-live="polite">{panel("Queue lab", tag + setting + charts.queue_lab(cur, be, pt, lo, hi) + tiles + note)}</div>'


def demo_choices():
    """Dropdown entries: neutral letters, so the list itself does not hint at a tier."""
    return [(f"Study {LETTERS[i]} (validation split, illustrative, not results)", uid) for i, uid in enumerate(pick_demo_studies())]


def show(study_uid):
    return card_html({**score_demo_study(study_uid), "scanner": scanner_info.demo_validation()}, with_banner=False)


def message_html(text):
    """A note box for fixed messages in live mode (refusal, missing folder, please wait)."""
    return f'<div class="cd"><div class="cd-note cd-origin" role="status">{html.escape(text)}</div></div>'


def live_from_folder(folder):
    """Live mode, path box: score a DICOM folder already on this laptop. Returns (card html, card or None)."""
    import infer_dicom  # loaded on first use: it needs pydicom and the ResNet50 weights
    folder = (folder or "").strip().strip('"')
    if not folder:
        return message_html("Type the path of a DICOM study folder on this laptop."), None
    try:
        card = infer_dicom.score_dicom_folder(folder)
        return card_html(card, with_banner=False), card
    except infer_dicom.SealedStudyError as e:
        return message_html(str(e)), None
    except (FileNotFoundError, ValueError, RuntimeError) as e:
        return message_html("Could not score this folder. " + str(e).splitlines()[0]), None


def show_live(folder):
    return live_from_folder(folder)[0]


def live_from_upload(zip_path, folder_paths):
    """Live mode, upload box: a ZIP of one study or a folder of DICOM files. Uploaded copies are deleted afterwards."""
    import upload_study
    try:
        card = upload_study.score_upload(zip_path or folder_paths)
        return card_html(card, with_banner=False), card
    except upload_study.UploadRefusal as e:
        return message_html(str(e)), None


def add_to_queue(queue, card, view_name):
    """Add the last live result to the worklist; re-sorted at once. Returns (queue, worklist html, message, new id)."""
    if card is None:
        return queue, worklist_html(queue, view_name), message_html("Score a study in Live mode first, then add it to the queue."), None
    try:
        queue = wl.add(queue, card, "live")
    except wl.QueueRefusal as e:
        return queue, worklist_html(queue, view_name), message_html(str(e)), None
    uid = card["study_uid"]
    msg = (f"Added to the worklist as arrival {max(r['arrival'] for r in queue)}. "
           f"It is number {wl.position(queue, uid, 'sorted')} of {len(queue)} in the sorted view "
           f"and number {wl.position(queue, uid, 'fifo')} in the FIFO view.")
    return queue, worklist_html(queue, view_name, new_uid=uid), message_html(msg), uid


def projector_style():
    """Full-screen layout and projector enlargement, placed in the page head: Gradio rewrites @media and @container rules
    given in css=, so they would stop matching. Very wide screens zoom the whole page (like browser zoom, so nothing overflows);
    the report card splits into two columns once it is wide enough (a container query, so card pictures stay one column)."""
    pj, ly = D['projector'], D['layout']
    return ("<style>"
            f"@media (min-width: {pj['min_width_px']}px) {{ html {{ zoom: {pj['zoom']}; }} }}"
            f"html body .gradio-container {{ width: 100% !important; max-width: min({ly['max_width_px']}px, {100 - 2 * ly['side_margin_vw']}vw) !important; margin: 0 auto !important; }}"
            "html body .gradio-container .main { width: 100%; max-width: none; }"
            "html body .gradio-container .cd { max-width: none !important; }"
            ".cd-card2 { container-type: inline-size; }"
            f"@container (min-width: {ly['two_columns_from_px']}px) {{ .cd-cols {{ grid-template-columns: 1fr 1fr; }} }}"
            "</style>")


def missing_files():
    """Required files that are not on disk (config.yaml demo.required_files). A folder must hold at least one file."""
    out = []
    for rel in D["required_files"]:
        f = ROOT / rel
        if not f.exists() or (f.is_dir() and not any(f.iterdir())):
            out.append(rel)
    return out


def error_html(missing, detail=""):
    """Plain error page: what is missing and what to do. No study content."""
    items = "".join(f"<li><code>{html.escape(m)}</code></li>" for m in missing)
    more = f'<p class="cd-small">Technical detail: {html.escape(detail)}</p>' if detail else ""
    body = (f'<div class="cd-note" role="alert">The app cannot start because some model or data files are missing or unreadable.</div>'
            + (f'<div class="cd-cap">Missing</div><ul>{items}</ul>' if items else "")
            + '<div class="cd-cap">What to do</div><ol><li>Check that the project folder is complete (for example <code>D:\\Calibration_Drift_ISEF</code>).</li>'
              '<li>Copy the missing files back from your backup. They are listed above, relative to the project folder.</li>'
              '<li>Close this window and start the app again with <code>Start_App.bat</code>.</li></ol>' + more)
    return f'<div class="cd">{top_html()}{panel("Cannot start", body)}{footer_html()}</div>'


def build_error(missing, detail=""):
    """A one-page app that only shows the error, so the user sees a clear message instead of a crash."""
    os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
    import gradio as gr
    with gr.Blocks(title="Calibration Drift: cannot start") as ui:
        gr.HTML(error_html(missing, detail))
    return ui, dict(css=CSS + f"\nbody, gradio-app, .gradio-container {{ background: {gradient('page')} !important; }}\nfooter {{ display: none !important; }}")


def build():
    os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")  # no calls to the internet
    import gradio as gr

    choices = demo_choices()
    # Local fonts only, so nothing is fetched from the web.
    theme = gr.themes.Base(font=G["fonts"]["body_stack"], font_mono=["monospace"])
    theme = theme.set(body_text_color=C["text"], body_background_fill=gradient("page"), block_label_text_color=C["text_2"],
                      block_title_text_color=C["text_2"], border_color_primary=C["axis"], color_accent=C["table_head"],
                      color_accent_soft=C["pill_bg"], button_secondary_background_fill=C["panel"],
                      button_secondary_background_fill_hover=C["pill_bg"], button_secondary_text_color=C["navy"],
                      button_secondary_text_color_hover=C["navy"], button_secondary_border_color=C["pill_border"],
                      button_primary_background_fill=C["table_head"], button_primary_background_fill_hover=C["header_1"],
                      button_primary_text_color=C["on_dark"], button_primary_text_color_hover=C["on_dark"],
                      input_background_fill=C["panel"])
    page_css = CSS + (f"\nbody, gradio-app, .gradio-container {{ background: {gradient('page')} !important; background-attachment: fixed !important; }}"
                      f"\n.gradio-container button[role=tab] {{ font-family: {HEAD}; font-weight: 700; color: {C['text_2']}; }}"
                      f"\n.gradio-container button[role=tab][aria-selected=true] {{ color: {C['navy']}; border-color: {C['table_head']}; }}"
                      f"\n.gradio-container button.primary, .gradio-container button.secondary {{ font-family: {HEAD}; font-weight: 700; }}"
                      f"\n.gradio-container :focus-visible {{ outline: 3px solid {C['navy']} !important; outline-offset: 2px; }}"
                      "\nfooter { display: none !important; }"
                      "\n.gradio-container * { transition: none !important; animation: none !important; }"  # design: no animation
                      "\n.pending { opacity: 1 !important; }")
    # Light theme only: reload once with ?__theme=light if the browser asked for dark.
    force_light = "<script>const u=new URL(window.location);if(u.searchParams.get('__theme')!=='light'){u.searchParams.set('__theme','light');window.location.replace(u);}</script>"
    head = force_light + projector_style()  # Gradio rewrites @media rules in css=, so this one goes in the page head
    # One click listener on the table: a click on a row sends that row's StudyInstanceUID to Python.
    row_click = ("element.addEventListener('click', (e) => { const tr = e.target.closest('tr[data-uid]'); if (tr) trigger('click', {uid: tr.dataset.uid}); });"
                 # keyboard: Enter or Space on a focused row opens it, like a click
                 "element.addEventListener('keydown', (e) => { const tr = e.target.closest('tr[data-uid]');"
                 " if (tr && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); trigger('click', {uid: tr.dataset.uid}); } });")
    up = D["upload"]
    first_queue = wl.start_queue()  # the same starting queue for every session; each session gets its own copy
    with gr.Blocks(title="Calibration Drift: report card (research demo)", delete_cache=(up["delete_cache_s"], up["delete_cache_s"])) as ui:
        queue = gr.State(first_queue)   # per browser session, in memory only
        view_name = gr.State("sorted")
        last_live = gr.State(None)
        new_uid = gr.State(None)
        gr.HTML(top_html())
        with gr.Tab("Demo mode"):
            pick = gr.Dropdown(choices=choices, value=choices[0][1], label="Demo study", interactive=True)
            card = gr.HTML(show(choices[0][1]))
            pick.change(show, pick, card, show_progress="hidden")
        with gr.Tab("Live mode"):
            # Two ways in: a path on this laptop, or an upload. Uploads are deleted as soon as scoring ends.
            folder = gr.Textbox(label="DICOM study folder on this laptop (local path)", placeholder=D["live"]["path_hint"])
            go = gr.Button("Score this folder", variant="primary")
            with gr.Row():
                zip_in = gr.File(label="Or upload a ZIP of one study", file_count="single")
                dir_in = gr.File(label="Or upload a folder of DICOM files", file_count="directory")
            go_up = gr.Button("Score upload", variant="primary")
            live = gr.HTML(message_html(D["live"]["start_message"]))
            add_btn = gr.Button("Add scan to queue", variant="secondary")
            add_msg = gr.HTML("")
        with gr.Tab("Worklist"):
            with gr.Row():
                sorted_btn = gr.Button("Sorted by probability", variant="primary")
                fifo_btn = gr.Button("FIFO view", variant="secondary")
                reset_btn = gr.Button("Reset queue", variant="secondary")
            wl_html = gr.HTML(worklist_html(first_queue), js_on_load=row_click)
            wl_card = gr.HTML(message_html("Click a row in the worklist to open its report card."))
        with gr.Tab("Queue lab"):
            QL, start = D["queue_lab"], ql.defaults()
            gr.HTML(f'<div class="cd"><p class="cd-sub">Move the sliders, then press Run. The simulator is the one behind H2. '
                    f'{html.escape(QL["label"])}.</p></div>')
            with gr.Row():  # sliders on the left, the result on the right; they stack on a narrow screen
                with gr.Column(scale=1, min_width=D["layout"]["lab_controls_min_px"]):
                    s_util = gr.Slider(QL["utilization"]["min"], QL["utilization"]["max"], start["utilization"], step=QL["utilization"]["step"],
                                       label="How busy the readers are (utilization)")
                    s_read = gr.Slider(QL["readers"]["min"], QL["readers"]["max"], start["readers"], step=QL["readers"]["step"], label="Number of readers")
                    s_med = gr.Slider(QL["median_read_min"]["min"], QL["median_read_min"]["max"], start["median_read_min"],
                                      step=QL["median_read_min"]["step"], label="Median read time (minutes)")
                    s_prev = gr.Slider(QL["prevalence_pct"]["min"], QL["prevalence_pct"]["max"], start["prevalence_pct"],
                                       step=QL["prevalence_pct"]["step"], label="Bleed rate (%)")
                    s_auc = gr.Slider(QL["auc"]["min"], QL["auc"]["max"], start["auc"], step=QL["auc"]["step"], label="AI ranking quality (AUC) to read out")
                    run_lab = gr.Button("Run simulation", variant="primary")
                with gr.Column(scale=2):
                    lab_out = gr.HTML(lab_html(start["utilization"], start["readers"], start["median_read_min"], start["prevalence_pct"], start["auc"]))
        with gr.Tab("Findings"):
            gr.HTML(findings_html())
        gr.HTML(footer_html())

        def run_queue_lab(u, r, m, pr, a, progress=gr.Progress()):
            return lab_html(u, r, m, pr, a, progress)
        run_lab.click(run_queue_lab, [s_util, s_read, s_med, s_prev, s_auc], lab_out)

        def wait():
            return message_html(D["live"]["wait_message"])
        go.click(wait, None, live, show_progress="hidden").then(live_from_folder, folder, [live, last_live], show_progress="hidden")
        go_up.click(wait, None, live, show_progress="hidden").then(
            live_from_upload, [zip_in, dir_in], [live, last_live], show_progress="hidden").then(
            lambda: (None, None), None, [zip_in, dir_in], show_progress="hidden")  # clear the boxes: the copies are already deleted
        add_btn.click(add_to_queue, [queue, last_live, view_name], [queue, wl_html, add_msg, new_uid], show_progress="hidden")

        def switch(name, q, nu):
            # The active view's button is filled (primary); the other is outlined.
            return (name, worklist_html(q, name, nu), gr.update(variant="primary" if name == "sorted" else "secondary"),
                    gr.update(variant="primary" if name == "fifo" else "secondary"))

        def reset():
            q = wl.start_queue()
            return (q, None, *switch("sorted", q, None), message_html("Queue reset to the starting studies."))

        def open_row(q, name, nu, evt: gr.EventData):
            data = evt._data if isinstance(evt._data, dict) else {}
            uid = data.get("uid")
            return worklist_html(q, name, nu, selected=uid), worklist_card(q, uid)

        sorted_btn.click(lambda q, nu: switch("sorted", q, nu), [queue, new_uid], [view_name, wl_html, sorted_btn, fifo_btn], show_progress="hidden")
        fifo_btn.click(lambda q, nu: switch("fifo", q, nu), [queue, new_uid], [view_name, wl_html, sorted_btn, fifo_btn], show_progress="hidden")
        reset_btn.click(reset, None, [queue, new_uid, view_name, wl_html, sorted_btn, fifo_btn, wl_card], show_progress="hidden")
        wl_html.click(open_row, [queue, view_name, new_uid], [wl_html, wl_card], show_progress="hidden")
    return ui, dict(theme=theme, css=page_css, head=head)


if __name__ == "__main__":
    gaps = missing_files()
    if gaps:
        ui, look = build_error(gaps)
    else:
        try:
            ui, look = build()
        except Exception as exc:  # an unreadable file: show it on the page instead of a crash
            ui, look = build_error([], f"{type(exc).__name__}: {str(exc).splitlines()[0] if str(exc) else ''}")
    print(f"App ready: open http://{D['host']}:{D['port']} in your browser. Keep this window open; close it to stop the app.")
    ui.launch(server_name=D["host"], server_port=D["port"], share=False, **look)
