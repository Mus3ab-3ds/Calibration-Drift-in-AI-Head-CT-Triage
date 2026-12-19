"""Search radiology reports for hemorrhage words, in tiers. Saves counts and flags to results/, never the text.

Tier 1: any mention. Tier 2: a sentence that mentions it with no negation word.
Tier 3: tier 2, and the sentence is not about the scalp, face or soft tissue.
This is a keyword screen, not a clinical reading: it needs human review of the tier 3 list.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import pandas as pd

from audit import REPORT_COL, load_workbooks

# Word stems: hemorrhage, hematoma, hemorrhagic, blood, and common abbreviations (SAH, SDH, EDH, ICH, IVH).
STEMS = r"кровоизлиян|кровоизл|гематом|геморраг|кровь|крови\b|\bсак\b|\bсдг\b|\bэдг\b|\bвмг\b|\bвжк\b"
# Negation can come before or after the word in Russian.
NEG = r"(\bне\b|\bнет\b|\bбез\b|отсутств|исключ)"
EXTRA = r"подкожн|мягких тканей|мягкотканн|подапоневр|параорбит|орбит|скулов|носа"

clin, _, _ = load_workbooks()
rows, tier3 = [], []
for _, r in clin.iterrows():
    text = "" if pd.isna(r[REPORT_COL]) else str(r[REPORT_COL]).lower()
    t1 = t2 = t3 = 0
    for sentence in re.split(r"[.;\n]", text):
        if not re.search(STEMS, sentence):
            continue
        t1 += 1
        if re.search(NEG, sentence):
            continue
        t2 += 1
        if re.search(EXTRA, sentence):
            continue
        t3 += 1
        tier3.append((r.batch, r.study_uid[-8:], sentence.strip()[:150]))
    rows.append({
        "study_uid": r.study_uid, "batch": r.batch, "ICH": str(r["ICH"]).strip(), "has_report": bool(text),
        "tier1_any": t1 > 0, "tier2_not_negated": t2 > 0, "tier3_not_extracranial": t3 > 0,
    })
d = pd.DataFrame(rows)
d.to_csv(ROOT / "results/audit_report_word_scan.csv", index=False)

summary = d.groupby(["batch", "ICH"]).agg(
    studies=("study_uid", "size"), with_report=("has_report", "sum"), tier1_any=("tier1_any", "sum"),
    tier2_not_negated=("tier2_not_negated", "sum"), tier3_not_extracranial=("tier3_not_extracranial", "sum"),
).reset_index()
summary.to_csv(ROOT / "results/audit_report_word_summary.csv", index=False)
print(summary.to_string(index=False))

for batch in ["200_300", "100_200", "300_400", "400_500"]:
    print(f"\n=== {batch}: tier 3 sentences, for review")
    for b, uid, s in tier3:
        if b == batch:
            print(f"[{uid}] {s}")
