"""Screen every study's report against its label, in both directions, to build a human review list.

A keyword screen cannot decide anything: it only selects what a person should read.
Normal-labelled: a clause mentions blood without being negated.
Bleed-labelled: no clause mentions blood without being negated, or there is no report.
Output contains report excerpts, so it stays local and must not be published.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import pandas as pd

from audit import REPORT_COL, load_workbooks

STEMS = r"кровоизл|гематом|геморраг|кровь|кровью|крови\b|\bсак\b|\bсдг\b|\bэдг\b|\bвмг\b|\bвжк\b|\bхсг\b|\bсубдурал\w* скоплен"
NEG_AFTER = r"не\s+(выявл|определ|обнаруж|визуализ|получен|отмеч|найден|установл)|\bнет\b|отсутств|исключ"
NEG_BEFORE = r"\bнет\b|\bбез\b[^,]{0,25}$|не\s+(выявл|определ|обнаруж|визуализ|получен|отмеч|найден)|отсутств|исключ"
POSITIVE_CUE = r"(?<!не )(определяется|определяются|визуализируется|выявлена|выявлено|признаки|картина)"
EXTRA = r"подкожн|мягких тканей|мягких тканях|мягкотканн|подапоневр|параорбит|орбит|скулов|\bноса\b|гайморов|пазух|глазн"
CLINICAL = r"клиническая информация|анамнез|направлен|диагноз"


def classify(clause):
    """Return None if the clause has no blood word or is negated; otherwise a short kind label."""
    hits = list(re.finditer(STEMS, clause))
    if not hits:
        return None
    for m in hits:
        before, after = clause[:m.start()], clause[m.end():]
        cue = re.search(POSITIVE_CUE, before[-60:]) and not re.search(r"\bне\b|\bнет\b", before[-60:])
        negated = re.search(NEG_AFTER, after) or re.search(NEG_BEFORE, before)
        if cue or not negated:
            if re.search(EXTRA, clause):
                return "extracranial"
            if "?" in clause:
                return "query"
            if re.search(CLINICAL, clause):
                return "clinical_info"
            return "finding"
    return None


def screen(text):
    """Split a report into clauses and classify each one."""
    out = []
    for clause in re.split(r"[.;\n]|\s[-–—]\s", text.lower()):
        kind = classify(clause)
        if kind:
            out.append((kind, clause.strip()))
    return out


def main():
    clin, _, _ = load_workbooks()
    # Keep the copy outside 0_100, as the audit does, but read reports from every copy.
    reports = clin.groupby("study_uid")[REPORT_COL].agg(lambda s: " . ".join(sorted(set(s.dropna().astype(str)))))
    first = clin.sort_values("batch", key=lambda b: b == "0_100").drop_duplicates("study_uid").set_index("study_uid")
    rows, excerpts = [], []
    for uid, text in reports.items():
        label = str(first.loc[uid, "ICH"]).strip()
        found = screen(text)
        kinds = [k for k, _ in found]
        if label == "normal":
            needs = "finding" in kinds or "clinical_info" in kinds or "query" in kinds
            direction = "normal label, report mentions intracranial blood"
        else:
            needs = "finding" not in kinds
            direction = "bleed label, report describes no intracranial blood"
        rows.append({"study_uid": uid, "batch": first.loc[uid, "batch"], "ICH": label, "has_report": bool(text),
                     "n_finding": kinds.count("finding"), "n_clinical": kinds.count("clinical_info"),
                     "n_query": kinds.count("query"), "n_extracranial": kinds.count("extracranial"), "review": needs})
        if needs:
            excerpts.append({"study": uid[-8:], "study_uid": uid, "batch": first.loc[uid, "batch"], "label": label, "direction": direction,
                             "has_report": bool(text), "kinds": ",".join(sorted(set(kinds))) or "none",
                             "excerpts": " || ".join(f"[{k}] {c[:230]}" for k, c in found) if found else text[:400]})
    d = pd.DataFrame(rows)
    d.to_csv(ROOT / "results/audit_report_screen_flags.csv", index=False)
    e = pd.DataFrame(excerpts).sort_values(["label", "batch", "study"])
    e.to_csv(ROOT / "data/audit_raw/review_candidates.csv", index=False, encoding="utf-8-sig")
    print(d.groupby(["ICH", "has_report"]).review.agg(["size", "sum"]).to_string())
    for label in ["normal", "hemorrhage"]:
        print(f"\n===== {label}")
        for r in e[e.label == label].itertuples():
            print(f"[{r.study}|{r.batch}|report={r.has_report}|{r.kinds}] {r.excerpts[:520]}")


if __name__ == "__main__":
    main()
