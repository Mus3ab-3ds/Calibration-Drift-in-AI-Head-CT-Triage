"""Small charts for the app, drawn as inline SVG (no chart package, works offline).

Every colour and size comes from config.yaml (design:). Charts never show a dataset label and never
mark a place in the head: the slab profile shows which slabs drove the score, not where anything is.
Marks differ by fill AND outline (not colour alone), and each chart has a text description for screen readers.
"""
import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import numpy as np

from infer_study import CFG

G = CFG["design"]
C = G["colors"]
K = G["chart"]
PX = G["sizes_px"]


def _text(x, y, s, anchor="start", weight=600, colour=None):
    return (f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{PX["caption"]}" font-weight="{weight}" '
            f'fill="{colour or C["text_2"]}">{html.escape(str(s))}</text>')


def _svg(height, label, body):
    """SVG shell: scales with the panel width, described for screen readers."""
    return (f'<svg viewBox="0 0 {K["width"]} {height}" width="100%" role="img" aria-label="{html.escape(label)}" '
            f'style="display:block;max-width:100%;height:auto"><title>{html.escape(label)}</title>{body}</svg>')


def legend(items):
    """HTML legend. items: (filled, text). Filled = solid navy square, not filled = outlined square."""
    cells = []
    for filled, text in items:
        style = (f"background:{C['navy']};border:2px solid {C['navy']}" if filled
                 else f"background:{C['panel_soft']};border:2px solid {C['text_2']}")
        cells.append(f'<span class="ch-key"><span class="ch-swatch" style="{style}" aria-hidden="true"></span>{html.escape(text)}</span>')
    return f'<div class="ch-legend">{"".join(cells)}</div>'


def slab_profile(card):
    """One bar per scored slab, in order along the scan. The k highest slab scores are filled, the rest outlined."""
    prof = sorted(card["slab_profile"], key=lambda s: s["z_mm"])
    n, k = len(prof), min(card["k"], len(prof))
    scores = np.array([s["slab_score"] for s in prof])
    top = set(np.argsort(-scores)[:k].tolist())
    lo, hi = min(0.0, scores.min()), max(0.0, scores.max())
    span = (hi - lo) or 1.0
    x0, x1, y0, y1 = K["margin_left"], K["width"] - K["margin_right"], K["margin_top"], K["profile_height"] - K["margin_bottom"]
    step = (x1 - x0) / n
    bar_w = max(1.0, step - K["bar_gap"])

    def y(v):
        return y1 - (v - lo) / span * (y1 - y0)

    parts = []
    for v in sorted({lo, 0.0, hi}):  # light guide lines with their values
        parts.append(f'<line x1="{x0}" x2="{x1}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="{C["rule"] if v else C["text_2"]}" stroke-width="1"/>')
        parts.append(_text(x0 - K["tick_gap"], y(v) + PX["caption"] / 3, f"{v:.1f}", "end"))
    for i, s in enumerate(prof):
        top_y, bot_y = sorted((y(s["slab_score"]), y(0.0)))
        h = max(K["min_bar_px"], bot_y - top_y)
        filled = i in top
        parts.append(
            f'<rect x="{x0 + i * step + K["bar_gap"] / 2:.1f}" y="{top_y:.1f}" width="{bar_w:.1f}" height="{h:.1f}" '
            f'fill="{C["navy"] if filled else C["panel_soft"]}" stroke="{C["navy"] if filled else C["text_2"]}" stroke-width="1">'
            f'<title>Slab {s["slab_index"]}, z {s["z_mm"]:.1f} mm, slab score {s["slab_score"]:.2f}'
            f'{" (one of the top " + str(k) + ")" if filled else ""}</title></rect>')
    base = K["profile_height"] - K["margin_bottom"] / 3
    parts.append(_text(x0, base, f"z = {prof[0]['z_mm']:.0f} mm"))
    parts.append(_text((x0 + x1) / 2, base, "slab position along the scan", "middle"))
    parts.append(_text(x1, base, f"z = {prof[-1]['z_mm']:.0f} mm", "end"))
    best = prof[int(np.argmax(scores))]
    label = (f"Slab score profile. {n} slabs in order along the scan. The {k} highest-scoring slabs are filled. "
             f"Highest slab score {best['slab_score']:.2f} at slab {best['slab_index']}, lowest {scores.min():.2f}.")
    return (_svg(K["profile_height"], label, "".join(parts))
            + legend([(True, f"The {k} highest-scoring slabs (the study score averages these)"), (False, "Other slabs")])
            + f'<div class="cd-small">Each bar is one slab; height is its slab score (vertical axis). The study score is the mean of the top {k}. '
              'This shows which slabs drove the score, not where anything is.</div>')


def queue_lab(cur, be, pt, model_lo, model_hi):
    """P95 wait of simulated bleeds: FIFO (flat) vs AI order across AUC, with the paired 95% interval as a band.

    cur: simulate_queue rows for one setting; be: break-even AUC (NaN if none); pt: the chosen AUC's row;
    model_lo / model_hi: this model's saved test AUCs (shifted, internal), shown as a shaded range.
    """
    hgt = K["lab_height"]
    x0, x1, y0, y1 = K["margin_left"] + 16, K["width"] - K["margin_right"] - 8, K["margin_top"] + 8, hgt - K["margin_bottom"] - 22
    fifo = float(cur.fifo_bleed_p95.iloc[0])
    ai = cur.fifo_bleed_p95 + cur.mean_diff
    lo_b, hi_b = cur.fifo_bleed_p95 + cur.ci_low, cur.fifo_bleed_p95 + cur.ci_high
    top = max(float(hi_b.max()), fifo) * 1.08
    xr = (0.5, 1.0)

    def X(v):
        return x0 + (v - xr[0]) / (xr[1] - xr[0]) * (x1 - x0)

    def Y(v):
        return y1 - v / top * (y1 - y0)

    p = []
    step = next(s for s in (5, 10, 20, 25, 50, 100, 200) if top / s <= 6)  # about 4 to 6 gridlines
    for t in np.arange(0, top, step):
        p.append(f'<line x1="{x0}" x2="{x1}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" stroke="{C["rule"]}" stroke-width="1"/>')
        p.append(_text(x0 - K["tick_gap"], Y(t) + PX["caption"] / 3, f"{t:.0f}", "end"))
    for t in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        p.append(_text(X(t), y1 + PX["caption"] + 4, f"{t:.1f}", "middle"))
    p.append(_text((x0 + x1) / 2, hgt - 6, "AI ranking quality (AUC)", "middle", 700))
    p.append(f'<text x="14" y="{(y0 + y1) / 2:.0f}" transform="rotate(-90 14 {(y0 + y1) / 2:.0f})" text-anchor="middle" font-size="{PX["caption"]}" '
             f'font-weight="700" fill="{C["text_2"]}">bleed P95 wait (min)</text>')
    if model_lo and model_hi:
        p.append(f'<rect x="{X(model_lo):.1f}" y="{y0}" width="{X(model_hi) - X(model_lo):.1f}" height="{y1 - y0}" fill="{G["tiers"]["Routine"]["soft"]}"/>')
        p.append(_text((X(model_lo) + X(model_hi)) / 2, y0 + PX["caption"], "this model", "middle", 700, G["tiers"]["Routine"]["text"]))
    band = " ".join(f"{X(a):.1f},{Y(v):.1f}" for a, v in zip(cur.auc, lo_b)) + " " + " ".join(f"{X(a):.1f},{Y(v):.1f}" for a, v in zip(cur.auc[::-1], hi_b[::-1]))
    p.append(f'<polygon points="{band}" fill="{C["header_3"]}" opacity="0.25"/>')
    p.append(f'<line x1="{X(0.5):.1f}" x2="{X(1.0):.1f}" y1="{Y(fifo):.1f}" y2="{Y(fifo):.1f}" stroke="{C["text_2"]}" stroke-width="3" stroke-dasharray="8 6"/>')
    p.append(f'<polyline points="{" ".join(f"{X(a):.1f},{Y(v):.1f}" for a, v in zip(cur.auc, ai))}" fill="none" stroke="{C["navy"]}" stroke-width="3.5"/>')
    for a, v in zip(cur.auc, ai):
        p.append(f'<circle cx="{X(a):.1f}" cy="{Y(v):.1f}" r="4" fill="{C["navy"]}"/>')
    if be == be:  # not NaN
        p.append(f'<line x1="{X(be):.1f}" x2="{X(be):.1f}" y1="{y0}" y2="{y1}" stroke="{C["note_bar"]}" stroke-width="4"/>')
        p.append(_text(X(be) + 6, y0 + PX["caption"] * 2.4, f"break-even {be:.2f}", "start", 700, C["navy"]))
    if pt is not None:  # the read-out point (Queue lab); the Findings tab shows the curve without it
        pv = pt["fifo_bleed_p95"] + pt["mean_diff"]
        p.append(f'<circle cx="{X(pt["auc"]):.1f}" cy="{Y(pv):.1f}" r="9" fill="{C["panel"]}" stroke="{C["navy"]}" stroke-width="4"/>')
    p.append(f'<line x1="{x0}" x2="{x1}" y1="{y1}" y2="{y1}" stroke="{C["text_2"]}" stroke-width="1.5"/>')
    label = (f"Simulated P95 wait of bleeds. FIFO {fifo:.1f} minutes at every AUC. AI order from {ai.iloc[0]:.1f} minutes at AUC "
             f"{cur.auc.iloc[0]:.2f} to {ai.iloc[-1]:.1f} at {cur.auc.iloc[-1]:.2f}. "
             + (f"Break-even AUC {be:.2f}." if be == be else "No break-even AUC in the simulated range."))
    leg = (f'<div class="ch-legend"><span class="ch-key"><span class="ch-swatch" style="border-top:3px dashed {C["text_2"]};height:0" aria-hidden="true"></span>FIFO</span>'
           f'<span class="ch-key"><span class="ch-swatch" style="background:{C["navy"]};height:4px" aria-hidden="true"></span>AI order (band = 95% CI of the paired difference)</span>'
           f'<span class="ch-key"><span class="ch-swatch" style="background:{C["note_bar"]};width:4px" aria-hidden="true"></span>break-even AUC</span>'
           + (f'<span class="ch-key"><span class="ch-swatch" style="border:3px solid {C["navy"]};border-radius:50%" aria-hidden="true"></span>your AUC</span>'
              if pt is not None else "")
           + '</div>')
    return _svg(hgt, label, "".join(p)) + leg


def score_context(card, val_probs):
    """Where this study's probability sits among the validation studies (no labels shown), with the two cutoffs.

    val_probs: calibrated probabilities of the validation studies, from the saved validation logits.
    Bars take the colour of the tier their range falls in; this study is a navy line.
    """
    hgt = K["context_height"]
    lo, hi, p_ = card["t_low"], card["t_high"], card["probability"]
    x0, x1, y0, y1 = K["margin_left"], K["width"] - K["margin_right"], K["margin_top"] + PX["caption"] + 8, hgt - K["margin_bottom"] - 6
    edges = np.linspace(0, 1, K["context_bins"] + 1)
    counts, _ = np.histogram(val_probs, edges)
    top = max(int(counts.max()), 1)

    def X(v):
        return x0 + v * (x1 - x0)

    def Y(v):
        return y1 - v / top * (y1 - y0)

    def tier_at(v):
        return "Urgent" if v >= hi else ("Routine" if v < lo else "Uncertain")

    parts = [f'<line x1="{x0}" x2="{x1}" y1="{y1}" y2="{y1}" stroke="{C["text_2"]}" stroke-width="1.5"/>']
    for a, b, n in zip(edges[:-1], edges[1:], counts):
        if n:
            t = G["tiers"][tier_at((a + b) / 2)]
            parts.append(f'<rect x="{X(a) + 1:.1f}" y="{Y(n):.1f}" width="{X(b) - X(a) - 2:.1f}" height="{y1 - Y(n):.1f}" fill="{t["fill"]}" opacity="0.85">'
                         f'<title>{n} validation studies with probability {a:.2f} to {b:.2f}</title></rect>')
    for c in (lo, hi):
        parts.append(f'<line x1="{X(c):.1f}" x2="{X(c):.1f}" y1="{y0 - 6}" y2="{y1}" stroke="{C["text_2"]}" stroke-width="2" stroke-dasharray="6 5"/>')
        parts.append(_text(X(c), y1 + PX["caption"] + 4, f"{c:.3f}", "middle", 700))
    parts.append(f'<line x1="{X(p_):.1f}" x2="{X(p_):.1f}" y1="{y0 - PX["caption"] - 4}" y2="{y1}" stroke="{C["navy"]}" stroke-width="4"/>')
    anchor = "end" if p_ > 0.6 else "start"
    parts.append(_text(X(p_) + (-8 if anchor == "end" else 8), y0 - 6, f"this study {p_:.2f}", anchor, 700, C["navy"]))
    for v in (0, 1):
        parts.append(_text(X(v), y1 + PX["caption"] + 4, str(v), "middle"))
    below = int((np.asarray(val_probs) < p_).sum())
    n = len(val_probs)
    label = (f"Histogram of {n} validation studies by calibrated probability, coloured by tier. This study's probability is {p_:.2f}; "
             f"{below} of {n} validation studies are lower. Cutoffs {lo:.3f} and {hi:.3f}.")
    return (_svg(hgt, label, "".join(parts))
            + f'<div class="cd-small">This study is higher than {below} of the {n} validation studies. Bars: validation studies by probability, '
              'in the colour of their tier. No labels are shown.</div>')


def forest(rows, xr, ticks, axis_title, label):
    """Estimate and 95% interval per row. rows: (name, est, lo, hi, colour). Saved numbers only."""
    lw = K["forest_label_w"]
    row_h = K["forest_row_h"]
    hgt = len(rows) * row_h + K["margin_bottom"] + 34
    x0, x1 = lw, K["width"] - 70

    def X(v):
        return x0 + (v - xr[0]) / (xr[1] - xr[0]) * (x1 - x0)

    y_axis = len(rows) * row_h + 8
    parts = [f'<line x1="{x0}" x2="{x1}" y1="{y_axis}" y2="{y_axis}" stroke="{C["text_2"]}" stroke-width="1.5"/>']
    for t in ticks:
        parts.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="4" y2="{y_axis}" stroke="{C["rule"]}" stroke-width="1"/>')
        parts.append(_text(X(t), y_axis + PX["caption"] + 6, f"{t:g}", "middle"))
    parts.append(_text((x0 + x1) / 2, hgt - 6, axis_title, "middle", 700))
    for i, (name, est, lo, hi, colour) in enumerate(rows):
        y = row_h * (i + 0.5) + 4
        parts.append(_text(x0 - 12, y + PX["caption"] / 3, name, "end", 700, C["text"]))
        parts.append(f'<line x1="{X(lo):.1f}" x2="{X(hi):.1f}" y1="{y:.1f}" y2="{y:.1f}" stroke="{colour}" stroke-width="5" stroke-linecap="round"/>')
        for v in (lo, hi):
            parts.append(f'<line x1="{X(v):.1f}" x2="{X(v):.1f}" y1="{y - 10:.1f}" y2="{y + 10:.1f}" stroke="{colour}" stroke-width="3"/>')
        parts.append(f'<circle cx="{X(est):.1f}" cy="{y:.1f}" r="9" fill="{colour}" stroke="{C["panel"]}" stroke-width="3"/>')
        parts.append(_text(X(hi) + 10, y + PX["caption"] / 3, f"{est:.3f}", "start", 700, colour))
    return _svg(hgt, label, "".join(parts))


def bars(rows, ymax, axis_title, label):
    """Vertical bars with their value on top. rows: (name, value, colour). Saved numbers only."""
    hgt = K["bars_height"]
    x0, x1, y0, y1 = K["margin_left"] + 16, K["width"] - K["margin_right"], K["margin_top"] + 24, hgt - K["margin_bottom"] - 26
    step = (x1 - x0) / len(rows)
    bw = step * 0.55

    def Y(v):
        return y1 - v / ymax * (y1 - y0)

    parts = []
    for t in np.linspace(0, ymax, 4):
        parts.append(f'<line x1="{x0}" x2="{x1}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" stroke="{C["rule"]}" stroke-width="1"/>')
        parts.append(_text(x0 - K["tick_gap"], Y(t) + PX["caption"] / 3, f"{t:.0f}", "end"))
    parts.append(f'<text x="14" y="{(y0 + y1) / 2:.0f}" transform="rotate(-90 14 {(y0 + y1) / 2:.0f})" text-anchor="middle" font-size="{PX["caption"]}" '
                 f'font-weight="700" fill="{C["text_2"]}">{html.escape(axis_title)}</text>')
    for i, (name, v, colour) in enumerate(rows):
        x = x0 + step * i + (step - bw) / 2
        parts.append(f'<rect x="{x:.1f}" y="{Y(v):.1f}" width="{bw:.1f}" height="{y1 - Y(v):.1f}" rx="6" fill="{colour}"/>')
        parts.append(_text(x + bw / 2, Y(v) - 8, f"{v:.1f}", "middle", 700, C["navy"]))
        parts.append(_text(x + bw / 2, y1 + PX["caption"] + 8, name, "middle", 700, C["text"]))
    parts.append(f'<line x1="{x0}" x2="{x1}" y1="{y1}" y2="{y1}" stroke="{C["text_2"]}" stroke-width="1.5"/>')
    return _svg(hgt, label, "".join(parts))


def reliability(bins, label):
    """Reliability diagram: mean stated probability vs observed share, one dot per bin (size = number of studies)."""
    hgt = K["reliability_height"]
    side = hgt - K["margin_bottom"] - 30 - K["margin_top"]
    x0, y0 = K["margin_left"] + 16, K["margin_top"]
    x1, y1 = x0 + side, y0 + side

    def X(v):
        return x0 + v * (x1 - x0)

    def Y(v):
        return y1 - v * (y1 - y0)

    parts = [f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" fill="{C["panel_soft"]}" stroke="{C["axis"]}"/>',
             f'<line x1="{X(0)}" y1="{Y(0)}" x2="{X(1)}" y2="{Y(1)}" stroke="{C["text_2"]}" stroke-width="2" stroke-dasharray="6 5"/>']
    for v in (0, 0.5, 1):
        parts.append(_text(X(v), y1 + PX["caption"] + 6, f"{v:g}", "middle"))
        parts.append(_text(x0 - K["tick_gap"], Y(v) + PX["caption"] / 3, f"{v:g}", "end"))
    nmax = max(b[2] for b in bins)
    pts = [(X(m), Y(f)) for m, f, _ in bins]
    parts.append(f'<polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in pts)}" fill="none" stroke="{C["table_head"]}" stroke-width="3"/>')
    for (m, f, n), (a, b) in zip(bins, pts):
        parts.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="{5 + 9 * n / nmax:.1f}" fill="{C["table_head"]}" opacity="0.85">'
                     f'<title>{n} studies: stated {m:.2f}, observed {f:.2f}</title></circle>')
    parts.append(_text((x0 + x1) / 2, hgt - 8, "stated probability", "middle", 700))
    parts.append(f'<text x="14" y="{(y0 + y1) / 2:.0f}" transform="rotate(-90 14 {(y0 + y1) / 2:.0f})" text-anchor="middle" font-size="{PX["caption"]}" '
                 f'font-weight="700" fill="{C["text_2"]}">observed share</text>')
    parts.append(_text(x1 + 16, Y(0.92), "dashed line = perfect", "start", 600))
    parts.append(_text(x1 + 16, Y(0.80), "dot size = number of studies", "start", 600))
    return _svg(hgt, label, "".join(parts))
