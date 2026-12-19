"""Check every text/background colour pair used by the app and the card pictures (WCAG 2.x contrast ratio).

Ratio = (lighter + 0.05) / (darker + 0.05), using relative luminance. Every pair must reach design.min_contrast (4.5).
Pairs: the 13 listed in DESIGN_SYSTEM.md section 2, plus the other text pairs the app draws.
For text on a gradient, the lightest gradient colour under the text is used (the worst case).
Run:  python tests/check_contrast.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import numpy as np
import yaml

G = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))["design"]
C, T = G["colors"], G["tiers"]
STEPS = 201  # points sampled along a gradient


def rgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def luminance(c):
    lin = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return float(0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2])


def ratio(fg, bg):
    a, b = sorted([luminance(rgb(fg) if isinstance(fg, str) else fg), luminance(rgb(bg) if isinstance(bg, str) else bg)], reverse=True)
    return (a + 0.05) / (b + 0.05)


def worst_on_gradient(fg, name, span=1.0):
    """Lowest ratio of `fg` over the part of a gradient that sits under centred text of width `span` (0-1)."""
    stops = [rgb(C[s]) for s in G["gradients"][name]["stops"]]
    pos = np.linspace(0, 1, len(stops))
    lo, hi = (1 - span) / 2, (1 + span) / 2
    worst = min(ratio(fg, np.array([np.interp(x, pos, [s[i] for s in stops]) for i in range(3)])) for x in np.linspace(lo, hi, STEPS))
    return worst


def pairs():
    """(what, text colour, background description, ratio) for every text style."""
    on = C["on_dark"]
    p = [  # DESIGN_SYSTEM.md section 2, in its order
        ("Navy on white", C["navy"], C["panel"]),
        ("Body on white", C["text"], C["panel"]),
        ("Caption on white", C["text_2"], C["panel"]),
        ("White on table head", on, C["table_head"]),
        ("White on panel border colour", on, C["panel_border"]),
        ("White on Urgent fill (mark)", on, T["Urgent"]["fill"]),
        ("White on Routine fill (mark)", on, T["Routine"]["fill"]),
        ("Dark on Uncertain fill (mark)", T["Uncertain"]["glyph"], T["Uncertain"]["fill"]),
        ("Note text on note background", C["note_text"], C["note_bg"]),
        ("Uncertain text on its soft background", T["Uncertain"]["text"], T["Uncertain"]["soft"]),
        ("Illustrative label on white", C["illustrative"], C["panel"]),
        ("Urgent text on its soft background", T["Urgent"]["text"], T["Urgent"]["soft"]),
        ("Routine text on its soft background", T["Routine"]["text"], T["Routine"]["soft"]),
        # Other text the app draws
        ("Pill text on pill background", C["navy"], C["pill_bg"]),
        ("Big numbers on tile background", C["navy"], C["panel_soft"]),
        ("Caption on tile background", C["text_2"], C["panel_soft"]),
        ("Table text on even row", C["text"], C["table_even_row"]),
        ("Warning text on white", C["note_text"], C["panel"]),
        ("Urgent bar label on white", T["Urgent"]["text"], C["panel"]),
        ("Uncertain bar label on white", T["Uncertain"]["text"], C["panel"]),
        ("Routine bar label on white", T["Routine"]["text"], C["panel"]),
        ("White on button hover", on, C["header_1"]),
        # Worklist tab (2026-11-11): rows are white, striped, or highlighted (hover / selected) in pill_bg
        ("Worklist probability on striped row", C["navy"], C["table_even_row"]),
        ("Worklist probability on highlighted row", C["navy"], C["pill_bg"]),
        ("Worklist ID on highlighted row", C["text"], C["pill_bg"]),
        ("Worklist row note on striped row", C["note_text"], C["table_even_row"]),
        ("Worklist row note on highlighted row", C["note_text"], C["pill_bg"]),
        ("Active view label on white", C["navy"], C["panel"]),
        ("Simulated-arrivals label on white", C["illustrative"], C["panel"]),
        ("Primary button text", on, C["table_head"]),
        ("Secondary button text", C["navy"], C["panel"]),
        ("Secondary button text, hover", C["navy"], C["pill_bg"]),
    ]
    for name in T:  # tier word in a worklist row, on each row background
        for bg_name in ("panel", "table_even_row", "pill_bg"):
            p.append((f"Worklist {name} word on {bg_name}", T[name]["text"], C[bg_name]))
    rows = [(what, fg, bg, ratio(fg, bg)) for what, fg, bg in p]
    # Text on the page background gradient (title, subtitle, picture label): lightest point anywhere on the page.
    for what, fg in (("Page title on page background", C["navy"]), ("Subtitle on page background", C["text_2"]),
                     ("Illustrative label on page background", C["illustrative"])):
        rows.append((what, fg, "page gradient (lightest point)", worst_on_gradient(fg, "page")))
    span = G["shape"]["title_text_span"]
    rows.append((f"White title on title bar (middle {span:.0%})", on, "header gradient under text", worst_on_gradient(on, "header", span)))
    rows.append(("White on title bar, light end (no text there)", on, C["header_3"], ratio(on, C["header_3"])))
    rows.append(("White footer text on footer strip", on, "footer gradient (all)", worst_on_gradient(on, "footer")))
    return rows


def check():
    """Rows that carry text. The light end of the title bar has no text on it, so it is reported but not required."""
    return [r for r in pairs() if "no text there" not in r[0]]


if __name__ == "__main__":
    need = G["min_contrast"]
    for what, fg, bg, r in pairs():
        flag = "info" if "no text there" in what else ("ok" if r >= need else "FAIL")
        print(f"{what:48s} {fg} on {bg:32s} {r:5.2f}:1  {flag}")
    worst = min(r for *_, r in check())
    print(f"lowest ratio for text {worst:.2f}:1, required {need}:1")
    sys.exit(0 if worst >= need else 1)
