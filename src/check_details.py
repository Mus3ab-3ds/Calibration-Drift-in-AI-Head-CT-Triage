"""Follow-up checks from the audit: repeat disagreements, dates, age and two-series studies. Prints no report text."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import pandas as pd

from audit import RAW, REPORT_COL, load_workbooks

clin, tech, _ = load_workbooks()
hdr = pd.read_csv(RAW / "series_headers.csv", low_memory=False)
splits = pd.read_csv(ROOT / "data/splits.csv")
y = splits.set_index("study_uid").hemorrhage

print("=== REPEATS THAT DISAGREE")
dup = clin[clin.study_uid.duplicated(keep=False)].sort_values(["study_uid", "batch"])
for col in ["epidural hemorrhage", "Comment"]:
    t = dup.groupby("study_uid").agg(pair=("batch", lambda s: " + ".join(s)), vals=(col, lambda s: " | ".join(repr(v) for v in s)))
    t = t[t.vals.map(lambda v: len(set(v.split(" | "))) > 1)]
    print(f"\n{col}: {len(t)} differ")
    print(t.groupby(["pair", "vals"]).size().to_string())
rep = dup.groupby("study_uid")[REPORT_COL].agg(lambda s: s.fillna("").astype(str).str.strip().nunique())
print("\nstudies whose report text differs:", int((rep > 1).sum()))
main = ["ICH", "subarachnoid hemorrhage", "subdural hemorrhage", "intracerebral hemorrhage", "multiple hemorrhages", "skull fracture"]
odd = dup[dup.study_uid.isin(rep[rep > 1].index)].drop(columns=[REPORT_COL])
print(odd[["batch", *main, "Comment"]].to_string(index=False))
print("\nsample pair with an unread header:")
print(dup[dup.study_uid.str.endswith("00101410131506010412010300111515")][["batch", "ICH"]].to_string(index=False))

print("\n=== DATES")
d = hdr.StudyDate.dropna().astype(int).astype(str)
print("unique dates", d.nunique(), "range", d.min(), d.max(), "missing", int(hdr.StudyDate.isna().sum()))
print(d.value_counts().head(5).to_dict())

print("\n=== AGE, from the technical sheets")
age = tech.drop_duplicates("study_uid")[["study_uid", "PatientAge"]].copy()
age["years"] = pd.to_numeric(age.PatientAge.astype(str).str.extract(r"(\d+)")[0], errors="coerce")
age["h"] = age.study_uid.map(y)
print(age.groupby("h").years.describe().round(1).to_string())

print("\n=== STUDIES WITH TWO SERIES")
hdr["SliceThickness"] = pd.to_numeric(hdr.SliceThickness, errors="coerce")
two = hdr[hdr.groupby("study_uid").study_uid.transform("size") == 2].copy()
print("studies", two.study_uid.nunique(), "by label", two.drop_duplicates("study_uid").study_uid.map(y).value_counts().to_dict())
rows = []
for uid, g in two.groupby("study_uid"):
    g = g.sort_values("n_files")
    rows.append({
        "files": f"{g.n_files.iloc[0]} / {g.n_files.iloc[1]}",
        "same_thickness": g.SliceThickness.nunique() == 1,
        "same_kernel": g.ConvolutionKernel.nunique() == 1,
        "thin": g.SliceThickness.iloc[0], "thick": g.SliceThickness.iloc[1],
        "kernel_a": g.ConvolutionKernel.iloc[0], "kernel_b": g.ConvolutionKernel.iloc[1],
    })
r = pd.DataFrame(rows)
print(r.head(14).to_string(index=False))
print("same thickness", int(r.same_thickness.sum()), "same kernel", int(r.same_kernel.sum()), "of", len(r))
print("\nimage type, all series:", hdr.ImageType.value_counts(dropna=False).head(6).to_dict())

print("\n=== SIZE, one series per study, keeping the largest")
keep = hdr.sort_values("n_files").drop_duplicates("study_uid", keep="last")
print("files if the largest series is kept:", int(keep.n_files.sum()))
print("files if the smallest series is kept:", int(hdr.sort_values("n_files").drop_duplicates("study_uid").n_files.sum()))
print("files per study, largest kept:", keep.n_files.describe().round(0).to_dict())
print("rows x columns:", (hdr.Rows.astype(str) + "x" + hdr.Columns.astype(str)).value_counts().head(5).to_dict())
print("rescale slope/intercept:", (hdr.RescaleSlope.astype(str) + "/" + hdr.RescaleIntercept.astype(str)).value_counts().head(6).to_dict())

print("\n=== STUDIES WITH NO READABLE HEADER")
readable = set(hdr.dropna(subset=["Manufacturer"]).study_uid)
missing = sorted(set(splits.study_uid) - readable)
print("studies", len(missing), "by label", pd.Series(missing).map(y).value_counts().to_dict())
print("of those, in the technical sheets:", len(set(missing) & set(tech.study_uid)))
