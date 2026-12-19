"""Inline SVG charts and icons for the deck. Values come in from deck_numbers.py; colours are CSS variables
set from config.yaml design tokens. Every chart has one fixed final state; animation classes only move toward it:
  rv      fade/rise in        draw   line draws itself (pathLength=1)
  grow-l / grow-r   interval halves grow out of the point estimate
  drift   a point starts at the ideal value and slides to its measured value
  loop    repeats forever (paused for screenshots, print and reduced motion)
"""
import re
from html import escape


def minus(s):
    """Typographic minus for negative numbers only (never inside words such as break-even)."""
    return re.sub(r"(?<![\w])-(?=\d)", "−", str(s))


def _txt(x, y, s, cls="ax", anchor="middle", extra=""):
    return f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" text-anchor="{anchor}" {extra}>{escape(minus(s))}</text>'


def auc_drop(drop, c, w=760, h=250):
    """Interval chart of the H1 AUC drop with its 95% CI and the zero line."""
    est, lo, hi, es, ls, hs = drop
    x0, x1, lo_ax, hi_ax = 40, w - 40, -0.10, 0.20
    X = lambda v: x0 + (v - lo_ax) / (hi_ax - lo_ax) * (x1 - x0)
    y = 120
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" '
           f'aria-label="AUC drop {minus(es)}, 95% CI {minus(ls)} to {minus(hs)}; the interval includes zero">']
    for t in (-0.1, 0.0, 0.1, 0.2):
        out.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="40" y2="{y + 50}" class="grid"/>')
        out.append(_txt(X(t), y + 92, f"{t:.1f}"))
    out.append(f'<rect x="{X(lo):.1f}" y="{y - 26}" width="{X(hi) - X(lo):.1f}" height="52" rx="26" class="ciglow rv" style="--i:9"/>')
    out.append(f'<line x1="{X(0):.1f}" x2="{X(0):.1f}" y1="30" y2="{y + 56}" class="zero"/>')
    out.append(_txt(X(0) - 12, 30, "no drop", "ax strong", "end"))
    out.append(f'<line x1="{X(est):.1f}" x2="{X(lo):.1f}" y1="{y}" y2="{y}" class="ci grow-l" style="--c:{c}"/>')
    out.append(f'<line x1="{X(est):.1f}" x2="{X(hi):.1f}" y1="{y}" y2="{y}" class="ci grow-r" style="--c:{c}"/>')
    out.append(f'<circle cx="{X(est):.1f}" cy="{y}" r="13" class="pt pop" style="--c:{c}"/>')
    out.append(_txt(X(est), y - 30, es, "lab strong"))
    out.append(_txt(X(lo), y + 48, ls, "lab rv", extra='style="--i:7"'))
    out.append(_txt(X(hi), y + 48, hs, "lab rv", extra='style="--i:7"'))
    out.append("</svg>")
    return "".join(out)


def slope_forest(rows, w=860, h=490):
    """Calibration slope with 95% CI per row; 1 = ideal. Each point starts at 1 and drifts to its value.
    rows: (label, (est, lo, hi, es, ls, hs), colour, hollow, ece_str)."""
    x0, x1 = 380, w - 150
    lo_ax, hi_ax = 0.0, 2.2
    X = lambda v: x0 + (v - lo_ax) / (hi_ax - lo_ax) * (x1 - x0)
    top, rh = 125, 112
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Calibration slope with 95% intervals; 1 is ideal">']
    base = top + rh * len(rows) - 40
    for t in (0, 0.5, 1.0, 1.5, 2.0):
        out.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{top - 30}" y2="{base}" class="{"zero" if t == 1 else "grid"}"/>')
        out.append(_txt(X(t), base + 38, f"{t:g}", "ax"))
    out.append(_txt(X(1), top - 62, "ideal = 1", "ax strong"))
    out.append(_txt(w - 60, top - 62, "ECE", "ax strong"))
    for i, (label, (est, lo, hi, es, ls, hs), col, hollow, ece) in enumerate(rows):
        y = top + i * rh + 20
        d = i * 0.35
        out.append(_txt(0, y + 10, label, "lab", "start"))
        out.append(f'<line x1="{X(est):.1f}" x2="{X(lo):.1f}" y1="{y}" y2="{y}" class="ci grow-l" style="--c:{col};--gd:{d + 1.6}s"/>')
        out.append(f'<line x1="{X(est):.1f}" x2="{X(min(hi, hi_ax)):.1f}" y1="{y}" y2="{y}" class="ci grow-r" style="--c:{col};--gd:{d + 1.6}s"/>')
        fill = "var(--panel)" if hollow else col
        out.append(f'<circle cx="{X(est):.1f}" cy="{y}" r="13" class="drift" '
                   f'style="--dx:{X(1) - X(est):.1f}px;--dd:{d + 0.5}s;fill:{fill};stroke:{col};stroke-width:5"/>')
        out.append(_txt(X(est), y - 26, es, "lab strong rv", extra=f'style="--i:{14 + i * 2}"'))
        out.append(_txt(w - 60, y + 10, ece, "lab strong rv", extra=f'style="--i:{14 + i * 2}"'))
    out.append("</svg>")
    return "".join(out)


def h2_curve(pts, be, band, hl, tok, w=880, h=640):
    """P95 bleed wait change vs FIFO (minutes) against AUC, main H2 setting.
    pts: [(auc, diff, lo, hi, beats)], be: break-even AUC, band: (lo, hi) of this model's AUC, hl: AUC to annotate."""
    x0, x1, y0, y1 = 150, w - 30, 60, h - 110
    ax_lo, ax_hi, ymin, ymax = 0.5, 1.0, -60, 40
    X = lambda a: x0 + (a - ax_lo) / (ax_hi - ax_lo) * (x1 - x0)
    Y = lambda v: y0 + (ymax - v) / (ymax - ymin) * (y1 - y0)
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" '
           'aria-label="Change in the 95th-percentile wait of bleeds against FIFO, by AUC; below zero means bleeds are read sooner">']
    out.append(f'<rect x="{x0}" y="{Y(0):.1f}" width="{x1 - x0}" height="{y1 - Y(0):.1f}" class="better rv" style="--i:1"/>')
    out.append(f'<rect x="{X(band[0]):.1f}" y="{y0}" width="{X(band[1]) - X(band[0]):.1f}" height="{y1 - y0}" class="band rv" style="--i:12"/>')
    out.append(_txt((X(band[0]) + X(band[1])) / 2, y0 - 16, "this model", "lab strong rv", extra='style="--i:12"'))
    for v in range(ymin, ymax + 1, 20):
        out.append(f'<line x1="{x0}" x2="{x1}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="{"zero" if v == 0 else "grid"}"/>')
        out.append(_txt(x0 - 16, Y(v) + 10, "FIFO 0" if v == 0 else (("+" if v > 0 else "") + str(v)), "ax strong" if v == 0 else "ax", "end"))
    for a in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        out.append(_txt(X(a), y1 + 58, f"{a:.1f}", "ax"))
    out.append(_txt((x0 + x1) / 2, y1 + 104, "AI ranking quality (AUC)", "ax strong"))
    up = " ".join(f"{X(a):.1f},{Y(hi):.1f}" for a, d, lo, hi, ok in pts)
    dn = " ".join(f"{X(a):.1f},{Y(lo):.1f}" for a, d, lo, hi, ok in reversed(pts))
    out.append(f'<polygon points="{up} {dn}" class="ciband rv" style="--i:10"/>')
    line = " ".join(f"{'M' if i == 0 else 'L'}{X(a):.1f},{Y(d):.1f}" for i, (a, d, lo, hi, ok) in enumerate(pts))
    out.append(f'<path d="{line}" pathLength="1" class="curve draw" style="--dw:1.2s"/>')
    for i, (a, d, lo, hi, ok) in enumerate(pts):
        out.append(f'<circle cx="{X(a):.1f}" cy="{Y(d):.1f}" r="7" class="dot rv" style="--i:{9 + i * 0.6:.1f}"/>')
    out.append(f'<line x1="{X(be):.1f}" x2="{X(be):.1f}" y1="{y0}" y2="{y1}" class="be drop" style="--i:16"/>')
    out.append(_txt(X(be) + 14, Y(-52), f"break-even AUC {be:.2f}", "lab strong rv", "start", 'style="--i:17"'))
    a, d, lo, hi, ok = next(p for p in pts if abs(p[0] - hl) < 1e-9)
    out.append(f'<circle cx="{X(a):.1f}" cy="{Y(d):.1f}" r="16" class="ring pop" style="--i:19"/>')
    out.append(f'<line x1="{X(a):.1f}" x2="{X(a):.1f}" y1="{Y(d) - 18:.1f}" y2="{Y(-27):.1f}" class="lead rv" style="--i:19"/>')
    out.append(_txt(x1, Y(-13), f"{tok['d']} min at AUC {a:.2f}", "lab strong rv", "end", 'style="--i:20"'))
    out.append(_txt(x1, Y(-25), f"95% CI {tok['lo']} to {tok['hi']}", "lab rv", "end", 'style="--i:20"'))
    out.append("</svg>")
    return "".join(out)


def ecg(w=1000, h=90, beats=4, cls="ecg draw"):
    """A clean heartbeat line (the poster's motif), drawn as SVG."""
    seg = w / beats
    d = [f"M0,{h * 0.6:.1f}"]
    for b in range(beats):
        s = b * seg
        p = lambda fx, fy: f"L{s + fx * seg:.1f},{fy * h:.1f}"
        d += [p(0.18, 0.6), p(0.24, 0.48), p(0.30, 0.6), p(0.38, 0.6), p(0.42, 0.72), p(0.47, 0.05),
              p(0.52, 0.92), p(0.56, 0.6), p(0.66, 0.6), p(0.74, 0.42), p(0.82, 0.6), p(1.0, 0.6)]
    return (f'<svg viewBox="0 0 {w} {h}" aria-hidden="true">'
            f'<path d="{" ".join(d)}" pathLength="1" class="{cls}"/></svg>')


# ---------------------------------------------------------------- icons (64 x 64, stroke icons)
def _ic(body, label=""):
    return f'<svg class="ic" viewBox="0 0 64 64" aria-hidden="true">{body}</svg>'


ICONS = {
    "stack": _ic('<rect x="18" y="8" width="34" height="40" rx="5" class="i2"/><rect x="13" y="13" width="34" height="40" rx="5" class="i2"/>'
                 '<rect x="8" y="18" width="34" height="40" rx="5" class="i1"/><path d="M15 30h20M15 38h20M15 46h12" class="i1"/>'),
    "hu": _ic('<defs><linearGradient id="hug" x1="0" y1="1" x2="0" y2="0"><stop offset="0" style="stop-color:var(--navy)"/><stop offset="1" style="stop-color:var(--soft)"/></linearGradient></defs>'
              '<rect x="22" y="6" width="20" height="52" rx="5" fill="url(#hug)" class="i1"/><path d="M46 14h8M46 32h8M46 50h8" class="i1"/>'),
    "window": _ic('<rect x="8" y="26" width="48" height="12" rx="4" class="i2"/><rect x="24" y="22" width="16" height="20" rx="4" class="i1 fillsoft"/>'
                  '<path d="M24 50l-6 6M40 50l6 6M18 56h28" class="i1"/>'),
    "net": _ic('<g class="i1"><circle cx="12" cy="16" r="5"/><circle cx="12" cy="32" r="5"/><circle cx="12" cy="48" r="5"/>'
               '<circle cx="32" cy="22" r="5"/><circle cx="32" cy="42" r="5"/><circle cx="52" cy="32" r="5"/></g>'
               '<path d="M17 16l10 6M17 32l10-10M17 32l10 10M17 48l10-6M37 22l10 10M37 42l10-10" class="i2"/>'),
    "bars": _ic('<path d="M8 56h48" class="i2"/><g class="fillnavy"><rect x="10" y="20" width="7" height="36" rx="2"/><rect x="21" y="30" width="7" height="26" rx="2"/>'
                '<rect x="32" y="12" width="7" height="44" rx="2"/></g><rect x="43" y="44" width="7" height="12" rx="2" class="i2"/>'),
    "sigmoid": _ic('<path d="M8 56V8M8 56h48" class="i2"/><path d="M10 52C30 52 30 12 54 12" class="i1"/>'),
    "lock": '<svg class="lock" viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="10" width="16" height="12" rx="3"/><path d="M8 10V7a4 4 0 0 1 8 0v3" fill="none"/></svg>',
    "clock": '<svg class="clock" viewBox="0 0 40 40" aria-hidden="true"><circle cx="20" cy="20" r="17"/><path class="hand loop" d="M20 20V8"/><circle cx="20" cy="20" r="2.5" class="hub"/></svg>',
}
