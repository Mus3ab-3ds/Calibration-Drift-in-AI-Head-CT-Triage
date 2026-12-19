"""Independent cross-check of deck/NUMBERS.md against the saved result files.
Does not import deck_numbers.py. Reads each source with the csv module and compares with the 'Value shown' column.
Run: python deck/build/crosscheck.py"""
import csv, json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
R = ROOT / "results"
def rows(f): return list(csv.DictReader(open(R / f, encoding="utf-8")))
shown = {}
for line in (ROOT / "deck" / "NUMBERS.md").read_text(encoding="utf-8").splitlines():
    c = [x.strip() for x in line.strip().strip("|").split("|")]
    if len(c) == 5 and c[0] not in ("Slide", "---"):
        shown[(c[0], c[1])] = c[2].replace("−", "-")
def S(slide, key):
    hit = [v for (s, k), v in shown.items() if s == str(slide) and k.startswith(key)]
    assert hit, (slide, key); return hit[0]
res = []
def chk(name, want, got):
    res.append((name, want, got, want == got))
head = {r["set"]: r for r in rows("sealed_headline.csv")}
chk("AUC internal", head["internal"]["auc"], S(6, "AUC internal test"))
chk("AUC shifted", head["shifted"]["auc"], S(6, "AUC shifted set"))
chk("slope internal", head["internal"]["slope"], S(6, "Calibration slope internal"))
chk("slope shifted", head["shifted"]["slope"], S(6, "Calibration slope shifted, raw"))
chk("ECE internal", head["internal"]["ece"].split()[0], S(6, "ECE internal"))
chk("ECE shifted", head["shifted"]["ece"].split()[0], S(6, "ECE shifted, raw"))
h1 = {r["quantity"]: r["estimate"] for r in rows("sealed_h1.csv")}
chk("AUC drop", h1["AUC drop (internal - shifted)"], S(6, "AUC drop"))
sc = rows("sealed_shift_calibration.csv")
cf = next(r for r in sc if "cross-fitted" in list(r.values())[0].lower())
chk("cross-fitted slope", cf["slope"], S(6, "Calibration slope shifted, cross-fitted"))
chk("cross-fitted ECE", cf["ece"].split()[0], S(6, "ECE shifted, cross-fitted"))
sd = rows("sealed_seed_auc.csv")
chk("seed SD present", True, ("0.005" in S(6, "Seed AUC SD")) and ("0.006" in S(6, "Seed AUC SD")))
sdv = sorted({round(float(r["sd"]), 3) for r in sd if r.get("sd")})
chk("seed SD values", [0.005, 0.006], sdv)
base = {r["quantity"]: r["estimate"] for r in rows("sealed_baseline.csv")}
chk("baseline AUC", base["Metadata baseline AUC (internal test)"], S(8, "Settings-only baseline AUC"))
chk("baseline diff", base["Difference (image - baseline)"], S(8, "Image minus baseline AUC"))
a = {r["split"]: r for r in rows("audit_per_split.csv")}
chk("train/val/test/shifted", [a["train"]["studies"], a["val"]["studies"], a["test"]["studies"], a["shifted"]["studies"]],
    [S(3, "Train studies"), S(3, "Validation studies"), S(3, "Internal test studies"), S("3", "Shifted test studies")])
chk("total", str(sum(int(a[k]["studies"]) for k in ("train", "val", "test", "shifted"))), S(3, "Total studies"))
chk("bleed share", f"{a['test']['prevalence_pct']} / {a['shifted']['prevalence_pct']}", S(3, "Bleed share"))
sw = [r for r in rows("h2_sweep.csv") if r["utilization"] == "0.85" and r["readers"] == "2" and r["prevalence"] == "0.1" and float(r["median_read_min"]) == 10.0]
p = lambda auc: next(r for r in sw if abs(float(r["auc"]) - auc) < 1e-9)
f = lambda x: f"{float(x):.1f}"
chk("FIFO P95", f(p(0.8)["fifo_bleed_p95"]) + " min", S(7, "FIFO bleed P95"))
r8 = p(0.8)
chk("AUC 0.8 diff", f"{f(r8['mean_diff'])} [{f(r8['ci_low'])}, {f(r8['ci_high'])}] min", S(7, "P95 change at AUC 0.80"))
chk("AUC 0.5 diff", "+" + f(p(0.5)["mean_diff"]) + " min", S("7 (notes)", "P95 change at AUC 0.50"))
be = rows("h2_break_even.csv")
mine = next(r for r in be if r["utilization"] == "0.85" and r["readers"] == "2" and r["prevalence"] == "0.1")
chk("break-even main", f"{float(mine['break_even_auc']):.2f}", S(7, "Break-even AUC, main"))
vals = [float(r["break_even_auc"]) for r in be]
chk("break-even range", f"{min(vals):.2f} to {max(vals):.2f}", S(7, "Break-even AUC range"))
first = next(r for r in sorted(sw, key=lambda r: float(r["auc"])) if r["beats_fifo"] == "True")
chk("first AUC beating FIFO equals break-even", float(first["auc"]), float(mine["break_even_auc"]))
h3 = rows("h3_main.csv")[0]
chk("H3", f"{f(h3['B0'])} / {f(h3['B1'])} / {f(h3['B2'])} min", S(8, "H3 B0"))
rec = json.load(open(ROOT / "outputs" / "recipe.json", encoding="utf-8"))
chk("top-k", str(rec["k"]), S(3, "Top-k"))
chk("seeds", str(len(rec["seeds"])), S(3, "Seeds"))
dm = rows("demo_match_check.csv")[0]
chk("demo card", f"{float(dm['saved_score']):.2f} / {float(dm['saved_probability']):.2f} / {dm['tier']}", S(4, "Demo card A").split(" (")[0])
bad = [r for r in res if not r[3]]
for r in res: print("OK " if r[3] else "BAD", r[0], "|", r[1], "|", r[2])
print(f"\n{len(res) - len(bad)} of {len(res)} checks agree")
