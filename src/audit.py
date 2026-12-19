"""Data audit (brief section 4, step 1).

Reads the 8 label workbooks and the Kaggle DICOM header scan, removes duplicate studies,
and produces reports/data_audit.md, results/audit_*.csv and data/splits.csv.
Reads no pixels and never writes report text to any output.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / ".pydeps")]

import numpy as np
import pandas as pd
import yaml
from scipy.stats import chi2_contingency, fisher_exact

CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
RAW = ROOT / CFG["paths"]["audit_raw"]
RESULTS = ROOT / CFG["paths"]["results"]
REPORTS = ROOT / CFG["paths"]["reports"]
BATCHES = ["0_100", "100_200", "200_300", "300_400", "400_500", "500_600", "600_700", "700_800"]
SUBTYPES = ["epidural hemorrhage", "subarachnoid hemorrhage", "subdural hemorrhage", "intracerebral hemorrhage"]
REPORT_COL = "Radiology text report (in russian)"


def fix_names(df):
    """Make the study id and comment column names the same in every workbook."""
    names = {}
    for c in df.columns:
        key = str(c).strip().lower()
        if key.replace("_", " ") == "study uid":
            names[c] = "study_uid"
        elif key == "comment":
            names[c] = "Comment"
    return df.rename(columns=names)


def load_workbooks():
    """Sheets are read by position because their names differ between workbooks."""
    clin, tech, notes = [], [], []
    for b in BATCHES:
        sheets = pd.read_excel(RAW / "xlsx" / f"{b}.xlsx", sheet_name=None)
        names = list(sheets)
        c, t = fix_names(sheets[names[0]].copy()), fix_names(sheets[names[1]].copy())
        if "ICH" not in c.columns:
            # 200_300 has no ICH header; the label values sit under the "epidural hemorrhage" header.
            values = set(c["epidural hemorrhage"].dropna().astype(str).str.strip())
            if values != {CFG["label"]["negative"]}:
                raise SystemExit(f"STOP: {b} has no ICH column and epidural holds {values}")
            c["ICH"] = c["epidural hemorrhage"].astype(str).str.strip()
            c["epidural hemorrhage"] = np.nan
            notes.append(f"`{b}` has no `ICH` header. All {len(c)} rows hold `normal` under `epidural hemorrhage`, read as the ICH value.")
        c["batch"], t["batch"] = b, b
        clin.append(c)
        tech.append(t)
    return pd.concat(clin, ignore_index=True), pd.concat(tech, ignore_index=True), notes


def check_duplicates(clin):
    """Do the repeated study ids carry the same label, subtypes, comment and report?"""
    dup = clin[clin.study_uid.duplicated(keep=False)]
    compare = ["ICH", *SUBTYPES, "multiple hemorrhages", "skull fracture", "Comment", REPORT_COL]
    rows = []
    for uid, g in dup.groupby("study_uid"):
        row = {"study_uid": uid, "batches": " + ".join(sorted(g.batch))}
        for col in compare:
            norm = g[col].map(lambda v: "" if pd.isna(v) else str(float(v)) if isinstance(v, (int, float)) else str(v).strip())
            row[f"same_{'report' if col == REPORT_COL else col}"] = norm.nunique() == 1
        rows.append(row)
    return pd.DataFrame(rows)


def add_flags(u):
    """Yes/no flags from the comment, the subtype cells and the report text. The text itself is dropped."""
    comment = u["Comment"].fillna("").astype(str).str.lower()
    cell = u["multiple hemorrhages"].fillna("").astype(str).str.strip()
    report = u[REPORT_COL].fillna("").astype(str)
    return u.assign(
        motion_any=comment.str.contains("mov"),
        motion_strong=comment.str.contains("strong"),
        artefact=comment.str.contains("artefact|artifact"),
        motion_or_artefact=comment.str.contains("mov|artefact|artifact"),
        neck_study=comment.str.contains("neck"),
        no_report=u[REPORT_COL].isna(),
        onmk_in_table=cell.str.contains("ОНМК", case=False, regex=False),
        cva_in_table=cell.str.fullmatch("CVA", case=False),
        onmk_in_report=report.str.contains("ОНМК", case=False, regex=False),
        other_cell_note=cell.isin(["опер", "Fracture"]),
    )


def load_makers():
    """Scanner maker per study, from the header scan plus the forced re-read of unreadable headers."""
    hdr = pd.read_csv(RAW / "series_headers.csv", low_memory=False)
    frames = [hdr[["study_uid", "Manufacturer"]]]
    reread = ROOT / "data/test_run/reread_headers.csv"
    if reread.exists():
        frames.append(pd.read_csv(reread)[["study_uid", "Manufacturer"]])
    makers = pd.concat(frames).dropna().groupby("study_uid").Manufacturer.agg(lambda x: sorted(set(x)))
    if (makers.map(len) > 1).any():
        raise SystemExit("STOP: a study has more than one scanner maker")
    return makers.map(lambda v: v[0])


def make_split(u):
    """Scanner split (user decision): Toshiba studies are split 70/15/15 stratified by label;
    every non-Toshiba study is the shifted test set, fully held out. The unit is the study."""
    s = CFG["split"]
    rng = np.random.default_rng(CFG["seed"])
    out = pd.Series("shifted", index=u.index, dtype=object)
    home = u[u.maker == CFG["shift"]["home_maker"]]
    for _, group in home.sort_values("study_uid").groupby("hemorrhage"):
        ids = rng.permutation(group.index.to_numpy())
        n_train, n_val = round(len(ids) * s["train"]), round(len(ids) * s["val"])
        out[ids[:n_train]] = "train"
        out[ids[n_train:n_train + n_val]] = "val"
        out[ids[n_train + n_val:]] = "test"
    return out


def compare(frame, y, column, bins=None):
    """Bleed vs normal per value. A study counts once per distinct value, so p and V are approximate."""
    d = frame[["study_uid", column]].dropna().copy()
    if bins:
        d[column] = pd.cut(pd.to_numeric(d[column], errors="coerce"), bins[0], labels=bins[1], right=False).astype(str)
    d = d.drop_duplicates()
    d["hemorrhage"] = d.study_uid.map(y)
    t = pd.crosstab(d[column], d.hemorrhage).reindex(columns=[1, 0], fill_value=0)
    t.columns = ["bleed_n", "normal_n"]
    t["bleed_pct"] = (100 * t.bleed_n / int((y == 1).sum())).round(1)
    t["normal_pct"] = (100 * t.normal_n / int((y == 0).sum())).round(1)
    t["gap_pct_points"] = (t.bleed_pct - t.normal_pct).round(1)
    t = t.sort_values(["bleed_n", "normal_n"], ascending=False)
    if len(t) > 1:
        chi2, p, _, _ = chi2_contingency(t[["bleed_n", "normal_n"]].to_numpy())
        v = float(np.sqrt(chi2 / t[["bleed_n", "normal_n"]].to_numpy().sum()))
    else:
        p, v = np.nan, np.nan
    return t.reset_index().rename(columns={column: "value"}), p, v


def two_by_two(flag, y, name):
    """Compare a yes/no flag between bleeds and normals, with a 95% CI on the gap."""
    a, n1 = int(flag[y == 1].sum()), int((y == 1).sum())
    b, n0 = int(flag[y == 0].sum()), int((y == 0).sum())
    _, p = fisher_exact([[a, n1 - a], [b, n0 - b]])
    p1, p0 = a / n1, b / n0
    se = np.sqrt(p1 * (1 - p1) / n1 + p0 * (1 - p0) / n0)
    gap = p1 - p0
    return {
        "flag": name, "bleed_n": a, "bleed_pct": round(100 * p1, 1), "normal_n": b, "normal_pct": round(100 * p0, 1),
        "gap_pct_points": round(100 * gap, 1), "gap_ci_low": round(100 * (gap - 1.96 * se), 1),
        "gap_ci_high": round(100 * (gap + 1.96 * se), 1), "fisher_p": f"{p:.2g}",
    }


def md(df):
    """Small Markdown table writer, so no extra package is needed."""
    head = "| " + " | ".join(map(str, df.columns)) + " |\n|" + "---|" * len(df.columns)
    return "\n".join([head, *["| " + " | ".join(map(str, r)) + " |" for r in df.itertuples(index=False)]])


def main():
    clin, tech, notes = load_workbooks()
    hdr = pd.read_csv(RAW / "series_headers.csv", low_memory=False)
    errors = pd.read_csv(RAW / "scan_errors.csv")

    # Duplicates: keep the copy outside 0_100, which is the batch made up mostly of repeats.
    dup_check = check_duplicates(clin)
    dup_check.to_csv(RESULTS / "audit_duplicates.csv", index=False)
    same_cols = [c for c in dup_check.columns if c.startswith("same_")]
    dup_summary = pd.DataFrame({"field": same_cols, "studies_matching": [int(dup_check[c].sum()) for c in same_cols], "of": len(dup_check)})
    pairs = dup_check.batches.value_counts().rename_axis("batches").reset_index(name="repeated_studies")
    u = clin.sort_values("batch", key=lambda b: b == "0_100").drop_duplicates("study_uid").reset_index(drop=True)
    # Copies can carry different comments, so a flag counts if either copy has it.
    all_comments = clin.groupby("study_uid").Comment.agg(lambda s: " | ".join(sorted(set(s.dropna().astype(str)))))
    u["Comment"] = u.study_uid.map(all_comments).replace("", np.nan)

    labels = set(u["ICH"].astype(str).str.strip())
    if labels != {CFG["label"]["positive"], CFG["label"]["negative"]}:
        raise SystemExit(f"STOP: unexpected labels {labels}")
    u["hemorrhage"] = (u["ICH"].astype(str).str.strip() == CFG["label"]["positive"]).astype(int)
    u = add_flags(u)
    # Exclusions decided by the user: the neck study, plus any listed in data/exclusions.csv.
    notes.append(f"Excluded as not a brain study: {int(u.neck_study.sum())} study marked 'Study of neck'.")
    u = u[~u.neck_study]
    extra = ROOT / "data/exclusions.csv"
    if extra.exists():
        listed = pd.read_csv(extra)
        notes.append(f"Excluded from report review: {int(u.study_uid.isin(listed.study_uid).sum())} studies listed in `data/exclusions.csv`.")
        u = u[~u.study_uid.isin(listed.study_uid)]
    u = u.reset_index(drop=True)
    y = u.set_index("study_uid").hemorrhage

    nums = u[SUBTYPES].apply(pd.to_numeric, errors="coerce").fillna(0)
    no_subtype = u[(u.hemorrhage == 1) & (nums.sum(axis=1) == 0)][["study_uid", "batch", "Comment"]]
    sub_in_normal = int(((u.hemorrhage == 0) & (nums.sum(axis=1) > 0)).sum())

    u["maker"] = u.study_uid.map(load_makers())
    if u.maker.isna().any():
        raise SystemExit(f"STOP: {int(u.maker.isna().sum())} studies have no scanner maker")
    u["split"] = make_split(u)
    u[["study_uid", "hemorrhage", "split", "maker", "batch"]].to_csv(ROOT / CFG["paths"]["splits"], index=False)

    flags = ["motion_any", "motion_strong", "artefact", "motion_or_artefact", "neck_study", "no_report", "onmk_in_table", "cva_in_table", "onmk_in_report", "other_cell_note"]
    per_split = u.groupby("split").agg(studies=("study_uid", "size"), bleeds=("hemorrhage", "sum"), **{f: (f, "sum") for f in flags}).reindex(["train", "val", "test", "shifted"]).reset_index()
    per_split.insert(3, "normals", per_split.studies - per_split.bleeds)
    per_split.insert(4, "prevalence_pct", (100 * per_split.bleeds / per_split.studies).round(1))
    per_split.to_csv(RESULTS / "audit_per_split.csv", index=False)
    maker_batch = pd.crosstab([u.maker, u.hemorrhage.map({0: "normal", 1: "bleed"})], u.batch).reset_index()
    maker_batch.columns = [str(c) for c in maker_batch.columns]
    maker_batch.to_csv(RESULTS / "audit_maker_batch.csv", index=False)

    yy = u.hemorrhage.to_numpy()
    flag_rows = pd.DataFrame([two_by_two(u[f].to_numpy(), yy, f) for f in flags])
    flag_rows.to_csv(RESULTS / "audit_flags_bleed_vs_normal.csv", index=False)
    motion_batch = u.groupby("batch").agg(studies=("study_uid", "size"), bleeds=("hemorrhage", "sum"), motion=("motion_any", "sum"), artefact=("artefact", "sum")).reset_index()
    wording = u.Comment.fillna("(none)").groupby([u.batch, u.hemorrhage]).value_counts().rename("n").reset_index()
    wording.to_csv(RESULTS / "audit_comment_wording.csv", index=False)

    # Headers cover most studies; the workbook's technical sheet fills studies whose header was unreadable.
    cols = ["Manufacturer", "ManufacturerModelName", "ConvolutionKernel", "SliceThickness", "KVP"]
    tech_fill = tech[tech.study_uid.isin(set(u.study_uid) - set(hdr.dropna(subset=["Manufacturer"]).study_uid))]
    tech_rows = tech_fill[["study_uid", *cols]]
    scan = pd.concat([hdr[["study_uid", *cols]].dropna(subset=["Manufacturer"]), tech_rows], ignore_index=True)
    scan["SliceThickness"] = pd.to_numeric(scan.SliceThickness, errors="coerce")
    studies_with_scanner = scan.study_uid.nunique()

    hdr["year"] = pd.to_numeric(hdr.StudyDate, errors="coerce").dropna().astype(int).astype(str).str[:4]
    thick = ([0, 1.0, 1.5, 2.5, 3.5, 100], ["<1 mm", "1 to <1.5 mm", "1.5 to <2.5 mm", "2.5 to <3.5 mm", ">=3.5 mm"])
    tables = {
        "Scanner maker": (scan, "Manufacturer", None), "Scanner model": (scan, "ManufacturerModelName", None),
        "Kernel": (scan, "ConvolutionKernel", None), "Slice thickness": (scan, "SliceThickness", thick),
        "Tube voltage (kVp)": (scan, "KVP", None),
    }
    sections, strength = [], []
    for title, (frame, col, bins) in tables.items():
        t, p, v = compare(frame, y, col, bins)
        t.to_csv(RESULTS / f"audit_confound_{col}.csv", index=False)
        strength.append({"variable": title, "values": len(t), "cramers_v": round(v, 3), "chi2_p": f"{p:.2g}"})
        sections.append(f"### {title}\n\n{md(t.head(15))}")
    strength = pd.DataFrame(strength)
    strength.to_csv(RESULTS / "audit_confound_strength.csv", index=False)

    batch = pd.crosstab(clin.batch, clin["ICH"].astype(str).str.strip()).reset_index()
    per_batch_unique = u.groupby("batch").agg(kept=("study_uid", "size"), bleeds=("hemorrhage", "sum")).reset_index()
    spread = hdr.groupby("study_uid").size().value_counts().sort_index().rename_axis("series_in_study").reset_index(name="studies")
    desc = hdr.SeriesDescription.value_counts(dropna=False).head(25).rename_axis("description").reset_index(name="series")
    orient = hdr.ImageOrientationPatient.value_counts(dropna=False).head(8).rename_axis("orientation").reset_index(name="series")
    files = hdr.assign(h=hdr.study_uid.map(y)).groupby("h").n_files.describe().round(1).reset_index()
    uid_match = int((hdr.study_uid == hdr.StudyInstanceUID).sum())

    text = f"""# Data audit

Generated by `src/audit.py`. One DICOM header was read per series; no pixels were read. Status: **provisional until the user confirms the items in the decision log.**

## Counts

| Item | Value |
|---|---|
| Label rows across 8 workbooks | {len(clin)} |
| Unique study ids | {len(u)} |
| Repeated study ids | {len(dup_check)} |
| Bleeds / normals after removing repeats | {int(u.hemorrhage.sum())} / {int((1 - u.hemorrhage).sum())} |
| Bleed prevalence | {100 * u.hemorrhage.mean():.1f}% |
| Series read in scan | {len(hdr)} |
| DICOM files in scanned series | {int(hdr.n_files.sum())} |
| Series whose first file was unreadable | {len(errors)} |
| Series with PatientID present | {int(hdr.PatientID.notna().sum())} |
| Folder id matches header StudyInstanceUID | {uid_match} of {len(hdr)} |
| Studies with scanner data after filling from sheets | {studies_with_scanner} |
| Bleed label with no subtype marked | {len(no_subtype)} |
| Normal label with a subtype marked | {sub_in_normal} |

The README states 800 studies, 800 patients and 400/400. The workbooks do not match that.

## Label notes

{chr(10).join('- ' + n for n in notes)}
- Repeats agree on the binary label in all {len(dup_check)} cases. They disagree on some subtype cells and comments. Subtypes are not used; comment flags count if either copy has them.

## Limits of the headers

- PatientID is blank in every readable header, so one patient per study cannot be verified. The split unit is the study.
- PatientSex is blank in every readable header.
- StudyDate has {hdr.StudyDate.dropna().nunique()} distinct values, with {int((hdr.StudyDate.dropna().astype(int) == 20230927).sum())} of {int(hdr.StudyDate.notna().sum())} series on 2023-09-27, while the README gives a 2020 to 2023 collection period. It looks like an export date, so it cannot test for a date confound.

## Repeated studies

{md(pairs)}

{md(dup_summary)}

## Labels per batch, before removing repeats

{md(batch)}

After removing repeats:

{md(per_batch_unique)}

## Split

Scanner split: Toshiba studies are split 70/15/15 by label (seed {CFG['seed']}); all other makers form the held-out shifted test set. The unit is the study because PatientID is blank. "Other makers" is a mix of GE, Siemens and Philips.

{md(per_split)}

## Scanner maker by batch and label

{md(maker_batch)}

## Bleed vs normal: flags

Gap is bleed % minus normal %, with a 95% CI. Comment wording varies by batch, so see the batch table before trusting the motion gap.

{md(flag_rows)}

{md(motion_batch)}

## Bleed vs normal: scanner, kernel, thickness, date

A study counts once per distinct value, so percentages can sum above 100 and p and V are approximate. Cramer's V: 0 means no link with the label, 1 means the variable gives away the label.

{md(strength)}

{chr(10).join(s + chr(10) for s in sections)}
## Series structure

{md(spread)}

Files per series (0 = normal, 1 = bleed):

{md(files)}

Top series descriptions:

{md(desc)}

Top orientations:

{md(orient)}
"""
    (REPORTS / "data_audit.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
