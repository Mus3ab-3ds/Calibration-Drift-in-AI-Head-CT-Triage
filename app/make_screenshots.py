"""Save results/demo_card_examples.png: one demo card per tier, labelled "Illustrative, not results".

The cards are drawn by the same card_html() and CSS as the app, then photographed with headless Edge.
Run:  python app/make_screenshots.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "app"), str(ROOT / ".pydeps")]

from app import card_html, picture_page
from infer_study import D, pick_demo_studies, score_demo_study
from shot import RESULTS, photograph

OUT = RESULTS / "demo_card_examples.png"


def main():
    # First demo study of each tier, in the order Urgent, Uncertain, Routine.
    cards = {}
    for uid in pick_demo_studies():
        c = score_demo_study(uid)
        cards.setdefault(c["tier"], c)
    page = picture_page("Three validation studies, one per tier, from demo mode. These cards are not study results.",
                        [card_html(cards[t], with_banner=False) for t in D["tiers"]], D["screenshot"]["width"])
    w, h = photograph(page, OUT, D["screenshot"]["width"])
    print("saved", OUT.relative_to(ROOT), w, "x", h)


if __name__ == "__main__":
    main()
