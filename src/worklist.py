"""Worklist for the demo app: a small reading queue, shown sorted by probability or in arrival (FIFO) order.

Illustrative only. It adds no results and shows no wait times (those come from the queue simulation).
The queue lives in memory for one browser session; nothing here writes to disk.
Rules:
- The starting queue is a seeded random sample of VALIDATION studies. The dataset label is never read.
- Sealed studies (internal test, shifted) are never queued. Duplicates (same StudyInstanceUID) are refused.
- At most `cap` rows. Rows never carry the dataset label.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import numpy as np
import pandas as pd

import infer_study as inf

W = inf.D["worklist"]
REFUSED = inf.D["live"]["refused_splits"]
NOTES = inf.D["live"]["origin_notes"]


class QueueRefusal(ValueError):
    """A study that may not join the queue (sealed, duplicate, or queue full)."""


def cutoff_values():
    """The tier cutoffs, from simulate_h3.cutoffs() through infer_study (never typed in)."""
    return inf.load_recipe()[3:]


def split_of(study_uid):
    """Split of a study in data/splits.csv (only the split column is read), or 'outside'."""
    s = pd.read_csv(inf.ROOT / inf.CFG["paths"]["splits"], usecols=["study_uid", "split"])
    hit = s.loc[s.study_uid == study_uid, "split"]
    return hit.iloc[0] if len(hit) else "outside"


def row_from_card(card, arrival, source):
    """One queue row. Only display fields plus the card; the dataset label is not part of a card."""
    return {"arrival": arrival, "study_uid": card["study_uid"], "tier": card["tier"], "probability": card["probability"],
            "source": source, "note": card.get("origin_note", ""), "card": card}


def start_queue():
    """Seeded sample of validation studies in a seeded arrival order; scores from cached features (instant)."""
    s = pd.read_csv(inf.ROOT / inf.CFG["paths"]["splits"], usecols=["study_uid", "split"])  # no label column read
    ids = np.array(sorted(s.loc[s.split == inf.D["allowed_split"], "study_uid"]))
    rng = np.random.default_rng(W["seed"])
    chosen = rng.choice(ids, size=W["start_size"], replace=False)
    arrivals = rng.permutation(chosen)
    return [row_from_card(inf.score_demo_study(uid), i + 1, "cached validation") for i, uid in enumerate(arrivals)]


def add(queue, card, source="live"):
    """New queue with this scored study added at the next arrival number. Refuses sealed, duplicate and overflow."""
    split = split_of(card["study_uid"])
    if split in REFUSED:
        raise QueueRefusal(inf.D["live"]["refusal"])
    if any(r["study_uid"] == card["study_uid"] for r in queue):
        raise QueueRefusal("This study is already in the queue.")
    if len(queue) >= W["cap"]:
        raise QueueRefusal(f"The queue is full ({W['cap']} studies). Press Reset queue to start again.")
    card = {**card, "origin_note": NOTES[split]}  # the note always follows the study's own split, never the caller
    return queue + [row_from_card(card, max((r["arrival"] for r in queue), default=0) + 1, source)]


def sorted_view(queue):
    """Highest calibrated probability first; ties broken by arrival number (earlier first)."""
    return sorted(queue, key=lambda r: (-r["probability"], r["arrival"]))


def fifo_view(queue):
    """Arrival order (first in, first out)."""
    return sorted(queue, key=lambda r: r["arrival"])


def view(queue, name):
    return sorted_view(queue) if name == "sorted" else fifo_view(queue)


def position(queue, study_uid, name="sorted"):
    """1-based place of a study in the chosen view."""
    return [r["study_uid"] for r in view(queue, name)].index(study_uid) + 1
