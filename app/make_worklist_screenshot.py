"""Save results/worklist_example.png: the worklist in both views (sorted and FIFO), labelled "Illustrative, not results".

Queue: the seeded starting queue of 10 validation studies, plus optionally one validation study scored live from its
DICOM folder (the same steps as pressing "Add scan to queue"). Drawn with the app's own worklist_html() and CSS.
Run:  python app/make_worklist_screenshot.py [DICOM study folder to add as a live row]
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "app"), str(ROOT / ".pydeps")]

import worklist as wl
from app import CFG, D, picture_page, worklist_html
from shot import RESULTS, photograph

OUT = RESULTS / "worklist_example.png"


def main(folder=None):
    queue, new = wl.start_queue(), None
    if folder:
        import infer_dicom
        card = infer_dicom.score_dicom_folder(folder)
        queue, new = wl.add(queue, card, "live"), card["study_uid"]
    gap = CFG["design"]["shape"]["gap_px"]
    width = 2 * D["screenshot"]["card_width"] + 2 * gap + 4 * gap  # two tables, the gap between them, page padding
    page = picture_page("The same simulated queue in both views. Left: sorted by calibrated probability. Right: FIFO (arrival order). "
                        "No wait times are shown.", [worklist_html(queue, "sorted", new), worklist_html(queue, "fifo", new)], width)
    w, h = photograph(page, OUT, width)
    print("saved", OUT.relative_to(ROOT), w, "x", h)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
