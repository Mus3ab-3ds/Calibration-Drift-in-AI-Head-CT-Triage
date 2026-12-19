"""Build one self-contained HTML file with the whole project, and a ZIP bundle of the files behind it.

Nothing is recomputed: every table is read from results/, reports/ or outputs/.
Excluded on purpose: CT data, features, slabs and the report review list (dataset license).
"""
import base64
import html
import json
import sys
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / ".pydeps")]

import markdown
import pandas as pd

R, REP, OUT = ROOT / "results", ROOT / "reports", ROOT / "outputs"
HTML_OUT = ROOT / "Calibration_Drift_ISEF_COMPLETE.html"
ZIP_OUT = ROOT / "Calibration_Drift_ISEF_bundle.zip"


def md(text):
    return markdown.markdown(text, extensions=["tables", "fenced_code"])


def md_file(path, drop_title=True):
    text = path.read_text(encoding="utf-8")
    if drop_title and text.startswith("# "):
        text = text.split("\n", 1)[1]
    return md(text)


def table(name, caption=None, cols=None):
    d = pd.read_csv(R / name)
    if cols:
        d = d[cols]
    cap = f"<p class='cap'>{html.escape(caption)} <span class='src'>Source: results/{name}</span></p>" if caption else f"<p class='cap'><span class='src'>Source: results/{name}</span></p>"
    return cap + d.to_html(index=False, border=0, classes="t", float_format=lambda v: f"{v:.3f}")


def code_block(path):
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".ipynb":
        nb = json.loads(text)
        text = "\n\n".join("".join(c["source"]) if isinstance(c["source"], list) else c["source"] for c in nb["cells"])
    return f"<details><summary><code>{html.escape(str(path.relative_to(ROOT)))}</code> ({len(text.splitlines())} lines)</summary><pre><code>{html.escape(text)}</code></pre></details>"


AT_A_GLANCE = """
| Question | Preregistered verdict | Key numbers |
|---|---|---|
| **H1** Does performance drop on other scanners? | **Not supported** (underpowered) | AUC 0.816 Toshiba test vs 0.767 other makers; drop 0.049 [-0.082, 0.171]; calibration not worse |
| **H2** Is there a break-even AUC below which triage does not beat FIFO? | **Supported** (simulation) | Break-even AUC 0.60 at the main setting; 0.50-0.65 across all settings |
| **H3** Does recalibration recover benefit lost to the shift? | **Untestable** (no benefit was lost) | L = -1.6 min [-5.0, 1.8]; recalibration alone cost 9.9 min [7.7, 12.3] |
| **Baseline** Does the image model clearly beat scan settings alone? | **No** | Image 0.816 vs settings-only 0.813; difference 0.003 [-0.104, 0.115]; within-group AUC 0.755 [0.554, 0.926] |

**Main lesson.** A good AUC is not proof that an AI sees the disease: a model that saw only scanner settings did as well. And better-calibrated probabilities do not automatically help patients: recalibration helped triage only when the tier cutoffs were re-derived too (post-hoc, +3.6 min [0.6, 7.0]), and plain sorting by raw score beat every tiered policy (36.2 vs 21.6 min on the Toshiba test).
"""

LOGIC = """
### Step 1: Data audit (`src/audit.py`, `notebooks/01_data_audit.ipynb`)
Read all 8 label workbooks and one DICOM header per series on Kaggle. Found 88 repeated study IDs (800 rows, 712 unique), a batch with no `ICH` column, blank patient IDs, and an export date in place of the scan date. Label = 1 if `ICH` is `hemorrhage`. The neck study and 12 studies whose reports contradict their label were excluded (never relabelled), leaving 699.

### Step 2: Split (`src/audit.py`)
Scanner split: Toshiba studies are split 70/15/15 by label into train (367), validation (79) and internal test (78). All GE, Siemens and Philips studies (175) form the shifted test set. Both test sets were sealed until the final scoring. The unit is the study, because patient IDs are blank.

### Step 3: Image conversion (`notebooks/03_preprocess_all.ipynb`, Kaggle CPU)
For each study: the series with the most slices, converted to Hounsfield units, sorted by position. Thin series (< 2.5 mm) were averaged into 5 mm slabs in HU. Brain window 40/80 HU, scaled to 0-1, resized to 224x224. Every slab was saved with a tissue measure. 712 studies, 0 errors.

### Step 4: Features (`notebooks/04_features.ipynb`, Kaggle GPU)
A frozen ImageNet ResNet50 turned each slab into 2,048 numbers. 28,631 slabs in 99 seconds. The ResNet50 was never trained on CT.

### Step 5: The AI head (`src/train_head.py`)
Slabs with tissue < 0.01 were dropped and at most 48 kept. One linear layer scores each slab; a study's score is the mean of its top-k slab scores. Weighted log loss, AdamW, early stopping on validation. Recipe chosen on validation from learning rate {0.0001, 0.0003, 0.001, 0.003} x k {1, 3, 5, 7, 10}: **learning rate 0.003, k = 10**. Three seeds; their logits are averaged.

### Step 6: Calibration (`src/calibrate.py`)
Platt scaling (one scale, one bias) fitted on validation: scale 0.964, bias -1.209. Temperature alone could not remove the shift caused by the weighted loss.

### Step 7: Sealed scoring (`src/evaluate_sealed.py`, run once, locked)
Toshiba test and shifted set scored once. AUC, sensitivity at 90% specificity, ECE, Brier, slope and intercept, all with study-level bootstrap 95% CIs (2,000 resamples). Also: H1, the metadata baseline, pooled within-group AUC, the prior-shift baseline, cross-fitted Platt on the shifted set, and per-maker AUC.

### Step 8: Queue simulation (`src/simulate_queue.py`, `src/simulate_h3.py`)
Discrete-event queue: Poisson arrivals, lognormal read times (median 10 min, spread 0.5), 2 readers, utilization 0.85, 10% bleeds, 2,000 cases per run (first 100 dropped), 50 paired seeds. Outcome: 95th-percentile wait of true bleeds. H2 used synthetic bell-curve scores; H3 used the real scores with a tiered policy (Routine < 0.149, Urgent >= 0.612, both from validation). Tested against exact queueing formulas (`src/test_simulate_queue.py`).

### Step 9: Post-hoc checks (labelled as such, none replaces a verdict)
Raw-score sorting vs tiers, recalibration with re-derived cutoffs, leave-one-maker-out cross-validation, contrast check, neck sensitivity check.
"""


def main():
    recipe = json.loads((OUT / "recipe.json").read_text())
    platt = json.loads((OUT / "platt.json").read_text())
    img = base64.b64encode((R / "fig_h2_break_even.png").read_bytes()).decode()
    sections = [
        ("summary", "1. Summary", md(AT_A_GLANCE) + "<h3>In plain language</h3>" + md_file(REP / "results_summary.md")),
        ("logic", "2. How it was done (the logic)", md(LOGIC)),
        ("data", "3. Data audit", md_file(REP / "data_audit.md")),
        ("results", "4. Results",
         "<h3>4.1 Sealed test results (scored once)</h3>"
         + table("sealed_headline.csv", "Headline: 3-seed mean logit, Platt from validation. Values are estimate [95% CI].")
         + table("sealed_seed_auc.csv", "AUC per seed and spread.")
         + table("sealed_calibration_side_by_side.csv", "Calibration side by side.")
         + table("sealed_h1.csv", "H1: internal versus shifted (unpaired bootstrap). Not supported.")
         + table("sealed_baseline.csv", "Image model versus metadata-only baseline, internal test.")
         + table("sealed_single_groups.csv", "Single groups, descriptive only.")
         + table("sealed_shift_calibration.csv", "Shifted-set calibration: raw, oracle prior-shift, cross-fitted Platt.")
         + table("sealed_shift_by_maker.csv", "Shifted set by maker, descriptive only.")
         + "<h3>4.2 H2: break-even AUC (simulation)</h3>"
         + f"<img alt='Break-even chart: change in slowest-5% bleed wait versus FIFO by AI AUC, for reader loads 0.60, 0.85 and 0.95' src='data:image/png;base64,{img}'>"
         + table("h2_break_even.csv", "Break-even AUC for every setting.")
         + table("h2_break_even_median.csv", "Break-even AUC by median read time (assumption sweep).")
         + table("fig_h2_break_even_table.csv", "Values plotted in the chart.")
         + "<h3>4.3 H3: recalibration and the tiered policy (simulation, real scores)</h3>"
         + table("h3_tier_counts.csv", "Studies and bleeds per tier.")
         + table("h3_main.csv", "Main setting. B = minutes sooner than FIFO for the slowest 5% of bleeds.")
         + table("h3_sweep.csv", "Sweep, descriptive.")
         + "<h3>4.4 Post-hoc checks</h3>"
         + table("posthoc_policies.csv", "Raw-score sorting versus tiers, and recalibration with re-derived cutoffs.")
         + table("leave_one_maker_out.csv", "Leave-one-maker-out cross-validation.")
         + table("posthoc_auc_without_contrast.csv", "AUC without studies whose report describes contrast.")
         + table("posthoc_neck_sensitivity.csv", "Neck sensitivity check.")
         + table("slab_neck_by_maker_label.csv", "Slab counts and neck extent by maker and label (medians).")),
        ("ai", "5. The AI",
         md(f"- **Feature extractor:** frozen ImageNet ResNet50 (torchvision `IMAGENET1K_V2`), 2,048 features per slab.\n"
            f"- **Head:** one linear layer per slab; study logit = mean of the top {recipe['k']} slab logits.\n"
            f"- **Training:** learning rate {recipe['lr']}, weight decay {recipe['weight_decay']}, weighted log loss, early stopping on validation; "
            f"epochs per seed {recipe['epochs_seed0']}, {recipe['epochs_seed1']}, {recipe['epochs_seed2']}.\n"
            f"- **Slabs:** tissue threshold {recipe['threshold']}, at most {recipe['max_slabs']} per study.\n"
            f"- **Calibration:** Platt scale {platt['scale']:.3f}, bias {platt['bias']:.3f}, fitted on validation.\n"
            "- **Weights:** `outputs/head_seed0.pt`, `head_seed1.pt`, `head_seed2.pt` (in the ZIP bundle).")
         + "<h3>Recipe search (validation only)</h3>" + pd.read_csv(OUT / "recipe_search.csv").to_html(index=False, border=0, classes="t", float_format=lambda v: f"{v:.3f}")),
        ("prereg", "6. Preregistration (with all deviations)", md_file(ROOT / "PREREGISTRATION.md")),
        ("limits", "7. Limitations", md_file(REP / "limitations.md")),
        ("log", "8. Decision log", md_file(REP / "decision_log.md")),
        ("numbers", "9. Poster numbers", pd.read_csv(REP / "poster_numbers.csv").to_html(index=False, border=0, classes="t")),
        ("code", "10. All code and notebooks",
         "<p>Click a file to open it.</p>" + code_block(ROOT / "config.yaml")
         + "".join(code_block(p) for p in sorted((ROOT / "notebooks").glob("*.ipynb")))
         + "".join(code_block(p) for p in sorted((ROOT / "src").glob("*.py")))),
    ]
    toc = "".join(f"<li><a href='#{i}'>{html.escape(t)}</a></li>" for i, t, _ in sections)
    body = "".join(f"<section id='{i}'><h2>{html.escape(t)}</h2>{c}</section>" for i, t, c in sections)
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Calibration Drift ISEF</title>
<style>
:root{{--bg:#fcfcfb;--ink:#0b0b0b;--ink2:#52514e;--line:#e4e3df;--code:#f0efec;--accent:#2a78d6}}
@media (prefers-color-scheme:dark){{:root{{--bg:#1a1a19;--ink:#f0efec;--ink2:#c3c2b7;--line:#383835;--code:#262624;--accent:#3987e5}}}}
body{{background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0}}
main{{max-width:1100px;margin:0 auto;padding:24px 16px 80px}}
h1{{font-size:30px;margin:8px 0 4px}} h2{{border-top:1px solid var(--line);padding-top:28px;margin-top:40px}}
a{{color:var(--accent)}} .sub{{color:var(--ink2)}}
table.t,table{{border-collapse:collapse;margin:8px 0 20px;font-size:13.5px;display:block;overflow-x:auto;max-width:100%}}
th,td{{border-bottom:1px solid var(--line);padding:5px 9px;text-align:left;vertical-align:top}}
th{{color:var(--ink2);font-weight:600}}
.cap{{margin:18px 0 2px;font-weight:600}} .src{{font-weight:400;color:var(--ink2);font-size:12.5px;margin-left:6px}}
pre{{background:var(--code);padding:12px;overflow-x:auto;font-size:12.5px;border-radius:6px}}
code{{font-family:ui-monospace,Consolas,monospace}} img{{max-width:100%;border-radius:6px;background:#fcfcfb}}
details{{margin:6px 0}} summary{{cursor:pointer}} nav ol{{columns:2}}
@media (max-width:640px){{nav ol{{columns:1}}}}
</style></head><body><main>
<h1>Calibration Drift in AI Head-CT Hemorrhage Triage</h1>
<p class="sub">Quantifying calibration drift and its effect on AI-based triage queue performance in head CT hemorrhage detection, across scanner and protocol groups. Complete project record, generated {date.today():%Y-%m-%d}.
Research study only: not a medical device and not for patient care. Contains no CT images or patient data. Private: dataset license CC BY-NC-ND 3.0.</p>
<nav><ol>{toc}</ol></nav>{body}</main></body></html>"""
    HTML_OUT.write_text(page, encoding="utf-8")

    include = [HTML_OUT, ROOT / "PREREGISTRATION.md", ROOT / "config.yaml", ROOT / "CLAUDE_CODE_BRIEF_Calibration_Drift_ISEF.md", ROOT / "CLAUDE.md"]
    include += sorted((ROOT / "src").glob("*.py")) + sorted((ROOT / "notebooks").glob("*"))
    include += [p for p in sorted(R.glob("*")) if p.is_file()]
    include += [p for p in sorted(REP.glob("*")) if p.suffix != ".xlsx"]
    include += [p for p in sorted(OUT.glob("*")) if p.is_file()] + [ROOT / "data/splits.csv", ROOT / "data/exclusions.csv"]
    with zipfile.ZipFile(ZIP_OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for p in include:
            if p.exists():
                z.write(p, p.relative_to(ROOT).as_posix())
    print(f"{HTML_OUT.name}: {HTML_OUT.stat().st_size / 1e6:.1f} MB")
    print(f"{ZIP_OUT.name}: {ZIP_OUT.stat().st_size / 1e6:.1f} MB, {len([p for p in include if p.exists()])} files")


if __name__ == "__main__":
    main()
