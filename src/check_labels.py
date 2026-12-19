"""Inspect the raw label workbooks: structure, label values, duplicates. Prints no report text."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / ".pydeps")]

import pandas as pd

X = ROOT / "data/audit_raw/xlsx"
BATCHES = ["0_100", "100_200", "200_300", "300_400", "400_500", "500_600", "600_700", "700_800"]
clin = []
for b in BATCHES:
    sheets = pd.read_excel(X / f"{b}.xlsx", sheet_name=None)
    names = list(sheets)
    # Sheet order, not sheet name: names vary between English, Russian and a Cyrillic look-alike letter.
    c = sheets[names[0]].copy()
    c = c.rename(columns={k: "study_uid" for k in c.columns if str(k).strip().lower().replace("_", " ") == "study uid"})
    c["batch"] = b
    clin.append(c)
    other = [k for k in c.columns if str(k) not in ("study_uid", "batch") and "report" not in str(k).lower()]
    print(f"\n=== {b}: sheets {names}, rows {len(c)}, unique uid {c.study_uid.nunique()}")
    print("  columns:", other)
    if "ICH" in c.columns:
        print("  ICH:", c["ICH"].value_counts(dropna=False).to_dict())
    else:
        print("  ICH: COLUMN MISSING")
    for k in other:
        if k == "ICH" or k == "Comment":
            continue
        odd = c[k].dropna()
        odd = odd[~odd.astype(str).isin(["0", "1", "0.0", "1.0"])]
        if len(odd):
            print(f"  non 0/1 in {k!r}:", odd.astype(str).value_counts().to_dict())
    if "Comment" in c.columns:
        print("  Comment:", c["Comment"].value_counts().to_dict())

a = pd.concat(clin, ignore_index=True)
print("\n=== ACROSS BATCHES")
print("rows", len(a), "unique uids", a.study_uid.nunique())
dup = a[a.study_uid.duplicated(keep=False)]
print("rows with a duplicated uid", len(dup), "unique duplicated uids", dup.study_uid.nunique())
pairs = dup.groupby("study_uid").batch.agg(lambda s: " + ".join(sorted(s))).value_counts()
print("batch pairs:", pairs.to_dict())
if "ICH" in a.columns:
    per = dup.groupby("study_uid")["ICH"].agg(lambda s: sorted(set(s.dropna().astype(str))))
    print("label sets among duplicates:", per.map(str).value_counts().to_dict())
main4 = ["epidural hemorrhage", "subarachnoid hemorrhage", "subdural hemorrhage", "intracerebral hemorrhage"]
for m in main4:
    a[m] = pd.to_numeric(a[m], errors="coerce")
a["any_sub"] = a[main4].fillna(0).sum(axis=1) > 0
print("\nICH by any of the 4 subtypes marked, per batch:")
print(pd.crosstab([a.batch, a["ICH"].fillna("ICH MISSING")], a.any_sub))

errors = pd.read_csv(ROOT / "data/audit_raw/scan_errors.csv")
print("\n=== SCAN ERRORS", len(errors))
print(errors.error.str[:100].value_counts().to_dict())
print(errors.head(3).to_string())
h = pd.read_csv(ROOT / "data/audit_raw/series_headers.csv", low_memory=False)
print("\n=== HEADERS: rows", len(h), "studies", h.study_uid.nunique(), "files", h.n_files.sum())
print("batch counts (last folder seen wins):", h.groupby("batch").study_uid.nunique().to_dict())
print("in labels, not scanned:", len(set(a.study_uid) - set(h.study_uid)), " scanned, not in labels:", len(set(h.study_uid) - set(a.study_uid)))
print("PatientID unique", h.PatientID.nunique(), "missing", h.PatientID.isna().sum(), "StudyInstanceUID unique", h.StudyInstanceUID.nunique())
print("folder name == header StudyInstanceUID:", (h.study_uid == h.StudyInstanceUID).sum(), "of", len(h))
