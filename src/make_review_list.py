"""Build the review list for a human reader. English summaries are Claude's reading of Russian reports, not a clinical opinion.

The file holds report excerpts, so it stays local and is not committed.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from audit import REPORT_COL, load_workbooks

EX, KEEP, NONE = "Exclude", "Keep", "Keep (cannot screen)"
CLEAR, BORDER = "Clear", "Borderline"
# study suffix: (proposal, confidence, English summary, Russian phrase to quote)
ROWS = {
    "01110011": (EX, CLEAR, "Chronic subdural hematoma present on the right, about 9 mm thick, 10-12 ml.", "хроническая субдуральная пластинчатая гематома"),
    "08120202": (EX, CLEAR, "Intracerebral hematoma in the left temporal lobe, late subacute to chronic, resolving.", "внутримозговой гематомы"),
    "14010005": (EX, BORDER, "After brain tumor surgery. Collection in the surgical bed with areas of hemorrhagic density.", "геморрагической плотности"),
    "01031014": (EX, CLEAR, "Intracerebral hematoma in the right hemisphere, in the resolving phase, forming a post-hemorrhagic cyst.", "внутримозговой гематомы"),
    "12021512": (EX, CLEAR, "Conclusion: signs most likely of a minimal intraventricular hemorrhage.", "внутрижелудочкового кровоизлияния"),
    "14090113": (EX, CLEAR, "Chronic subdural hematoma seen in the left hemisphere.", "хроническая субдуральная гематома"),
    "15081012": (EX, CLEAR, "After drainage of a chronic subdural hematoma. Subdural hematoma of mixed density and air still present.", "субдуральной гематомы неоднородной"),
    "05090610": (EX, CLEAR, "Multiple intracerebral hemorrhages in the cerebellum, deep structures and right frontal lobe, age unknown.", "кровоизлияние в мозжечке"),
    "09130503": (EX, CLEAR, "Hemorrhagic infarct of the right parietal lobe, with confluent petechial hemorrhages, enlarging.", "геморрагический инфаркт"),
    "12080613": (EX, CLEAR, "Subarachnoid hemorrhage with blood filling the ventricles.", "заполнены кровью"),
    "00020215": (KEEP, BORDER, "After surgery that removed an intracerebral hematoma. Report says blood in brain, ventricles and membranes has fully resolved. Marked edema remains.", "полностью разрешились"),
    "02101410": (KEEP, BORDER, "After drainage of a chronic subdural hematoma. Report says it is no longer seen and there are no signs of subarachnoid hemorrhage.", "более не определяется"),
    "03090702": (KEEP, BORDER, "Calcified right frontal lesion. A petrified old hematoma is one possibility, along with a mass or cavernoma.", "петрифицированной хронической внутримозговой гематомой"),
    "15040702": (KEEP, BORDER, "After surgery that removed acute epidural and intracerebral hematomas. Current scan describes softened brain tissue and fractures, with no hematoma described.", "Удаление острой эпидуральной гематомы"),
    "15151515": (KEEP, BORDER, "Second day after surgery. Report says subdural and intracerebral hematomas were fully removed. Tissue necrosis remains.", "эвакуирована полностью"),
    "11010812": (KEEP, CLEAR, "Referral question only ('SAH?'). Report concludes no intracranial hemorrhage.", "интракраниальные кровоизлияния"),
    "12020508": (KEEP, CLEAR, "Referral question only ('SAH?'). Report concludes no intracranial hemorrhage.", "интракраниальные кровоизлияния"),
    "00050108": (KEEP, CLEAR, "False alarm from a typing error. Report says no signs of hemorrhage were found.", "признаков кровоизлияния"),
    "07151510": (KEEP, CLEAR, "History only: a subdural hematoma drained in 2019. Current scan shows no abnormal focus.", "хронической субдуральной гематомы"),
    "02060211": (EX, CLEAR, "Bleed label, but only history: a subdural hematoma drained in 2020. No current blood described.", "Состояние после дренирования"),
    "04091006": (EX, BORDER, "Bleed label, but the report describes removal of an epidural empyema (pus), with residual gas-containing material. Blood is not named.", "эпидуральной эмпиемы"),
    "05100102": (KEEP, BORDER, "Bleed label. Report is unsure: 'hemorrhage? vascular structure?' in the left cerebral peduncle.", "участка кровоизлияния"),
    "06150410": (KEEP, BORDER, "Bleed label. Right frontal mass; report says a hemorrhage inside it cannot be excluded.", "нельзя исключить участок кровоизлияния"),
    "15130514": (KEEP, BORDER, "Bleed label. Crescent-shaped left collection, 8 mm, reported as 'chronic subdural hematoma?'.", "Хроническая субдуральная гематома"),
    "02011114": (KEEP, BORDER, "Bleed label. Report is unsure: 'cannot exclude hemorrhage?' and 'convexity SAH?'.", "нельзя исключить кровоизлияние"),
    "01001001": (KEEP, CLEAR, "False alarm from the screen. Report describes large subdural hematomas, which supports the bleed label.", "субдуральной гематомы больших размеров"),
    "08051105": (NONE, CLEAR, "Bleed label, no report in the dataset.", None),
    "04021314": (NONE, CLEAR, "Bleed label, no report in the dataset.", None),
    "05120702": (NONE, CLEAR, "Bleed label, no report in the dataset.", None),
}
README = [
    "Report review list: head CT hemorrhage labels",
    "",
    "Purpose: the dataset labels each scan as hemorrhage or normal. A student research project checks those labels against the radiology reports before any AI model is trained. Studies whose report contradicts the label are excluded, not relabelled.",
    "",
    "Rule being applied",
    "- Labelled normal: exclude if the report clearly describes intracranial blood at this scan, whether acute, chronic or resolving.",
    "- Labelled bleed: exclude if a report exists and describes no intracranial blood at this scan.",
    "- History of a past bleed that the report says is gone does not count as blood at this scan.",
    "- Unsure wording, such as 'hemorrhage?', is kept, because the report is not clear.",
    "- A missing report cannot be screened, so the study keeps its label and is counted as a limitation.",
    "",
    "What we are asking you to check",
    "- Do you agree with each proposal? Use the 'Reviewer decision' column. 'Borderline' rows matter most.",
    "- Should studies after recent brain surgery count as normal? Rows 10, 15, 16, 18 and 19 in the review sheet raise this.",
    "- Is the rule above reasonable?",
    "",
    "How this list was made",
    f"- A keyword screen read all 712 unique studies and selected the {len(ROWS)} in the review sheet. The 2 normal studies with no report are on their own sheet.",
    "- English summaries are an AI assistant's reading of Russian reports. They are not a clinical opinion and may contain errors. Please ask a medically trained reader to check them if possible.",
    "- A keyword screen can miss cases. Studies not listed were not read by a person.",
    "",
    "Handling: research use only. The dataset license is CC BY-NC-ND 3.0, so please do not publish or redistribute this file.",
]


def main():
    clin, _, _ = load_workbooks()
    reports = clin.groupby("study_uid")[REPORT_COL].agg(lambda s: " . ".join(sorted(set(s.dropna().astype(str)))))
    first = clin.sort_values("batch", key=lambda b: b == "0_100").drop_duplicates("study_uid").set_index("study_uid")
    flagged = pd.read_csv(ROOT / "results/audit_report_screen_flags.csv")
    expected = set(flagged[flagged.review].study_uid.str[-8:])
    if expected != set(ROWS):
        raise SystemExit(f"STOP: list differs from the screen: {sorted(expected ^ set(ROWS))}")

    rows = []
    for uid, text in reports.items():
        key = uid[-8:]
        if key not in ROWS:
            continue
        proposal, confidence, english, phrase = ROWS[key]
        quote = ""
        if phrase:
            found = [s.strip() for s in re.split(r"(?<=[.;])\s", text) if phrase.lower() in s.lower()]
            if not found:
                raise SystemExit(f"STOP: quote not found for {key}")
            quote = found[0][:300]
        label = str(first.loc[uid, "ICH"]).strip()
        rows.append({"Study": key, "Batch": first.loc[uid, "batch"], "Dataset label": label, "English summary": english,
                     "Russian excerpt": quote, "Proposed action": proposal, "Confidence": confidence,
                     "Reviewer decision": "", "Reviewer note": "", "Full study ID": uid})
    d = pd.DataFrame(rows)
    d["order"] = d["Dataset label"].map({"normal": 0, "hemorrhage": 1})
    d["p"] = d["Proposed action"].map({EX: 0, KEEP: 1, NONE: 2})
    d["c"] = d["Confidence"].map({CLEAR: 0, BORDER: 1})
    d = d.sort_values(["order", "p", "c", "Study"]).drop(columns=["order", "p", "c"]).reset_index(drop=True)
    d.insert(0, "Row", d.index + 1)

    no_rep = flagged[(flagged.ICH == "normal") & (~flagged.has_report)]
    extra = pd.DataFrame({"Study": no_rep.study_uid.str[-8:], "Batch": no_rep.batch, "Dataset label": "normal",
                          "Note": "No report in the dataset. Keeps its label; counted as a limitation.", "Full study ID": no_rep.study_uid})

    path = ROOT / "reports/report_review_list.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        pd.DataFrame({"Read me": README}).to_excel(w, sheet_name="Read me", index=False, header=False)
        d.to_excel(w, sheet_name="Review", index=False)
        extra.to_excel(w, sheet_name="Normal, no report", index=False)
        summary = d.groupby(["Dataset label", "Proposed action", "Confidence"]).size().rename("Studies").reset_index()
        summary.to_excel(w, sheet_name="Summary", index=False)

        book = w.book
        sheet = book["Read me"]
        sheet.column_dimensions["A"].width = 110
        for row in sheet.iter_rows():
            row[0].alignment = Alignment(wrap_text=True, vertical="top")
        sheet["A1"].font = Font(bold=True, size=14)
        for cell in sheet["A"]:
            if cell.value in ("Rule being applied", "What we are asking you to check", "How this list was made"):
                cell.font = Font(bold=True)

        widths = {"Row": 5, "Study": 11, "Batch": 10, "Dataset label": 12, "English summary": 55, "Russian excerpt": 55,
                  "Proposed action": 13, "Confidence": 11, "Reviewer decision": 14, "Reviewer note": 25, "Full study ID": 30}
        sheet = book["Review"]
        for i, col in enumerate(d.columns, 1):
            sheet.column_dimensions[get_column_letter(i)].width = widths[col]
        tint = PatternFill("solid", fgColor="F8D7DA")
        pale = PatternFill("solid", fgColor="FFF3CD")
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
            row[6].fill = tint if row[6].value == EX else PatternFill()
            row[7].fill = pale if row[7].value == BORDER else PatternFill()
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        sheet.freeze_panes = "C2"
        for name in ("Normal, no report", "Summary"):
            s = book[name]
            for i in range(1, s.max_column + 1):
                s.column_dimensions[get_column_letter(i)].width = 28
            for cell in s[1]:
                cell.font = Font(bold=True)

    print(summary.to_string(index=False))
    print(d[["Row", "Study", "Dataset label", "Proposed action", "Confidence"]].to_string(index=False))
    print("normal, no report:", list(extra.Study))


if __name__ == "__main__":
    main()
