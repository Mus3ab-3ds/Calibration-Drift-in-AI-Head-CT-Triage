"""Save results/live_card_example.png: one live-mode card from a DICOM folder, labelled "Illustrative, not results".

Uses the same card_html() and CSS as the app, photographed with headless Edge (local file, no internet).
Run:  python app/make_live_screenshot.py <DICOM study folder>
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "app"), str(ROOT / ".pydeps")]

from app import card_html, picture_page
from infer_dicom import CFG, D, score_dicom_folder
from shot import RESULTS, photograph

OUT = RESULTS / "live_card_example.png"


def main(folder):
    card = score_dicom_folder(folder)
    width = D["screenshot"]["card_width"] + 4 * CFG["design"]["shape"]["gap_px"]  # card plus the page padding on both sides
    page = picture_page("One validation study scored from its DICOM folder on this laptop's CPU. Not a study result.",
                        [card_html(card, with_banner=False)], width)
    w, h = photograph(page, OUT, width)
    print("saved", OUT.relative_to(ROOT), w, "x", h, "| seconds", {k: round(v, 1) for k, v in card["seconds"].items()})


if __name__ == "__main__":
    main(sys.argv[1])
