"""Read every deck number from the saved project files. Nothing here computes on sealed data:
it only parses strings that evaluate_sealed.py, simulate_queue.py and simulate_h3.py already wrote.

Every value is registered with reg(...) so NUMBERS.md can list slide, value, source file and location.
"""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "results"
LEDGER = []          # rows for NUMBERS.md: slide, what, shown, source, location


def rows(name):
    with open(RES / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ci(s):
    """'0.816 [0.707, 0.919]' -> (est, lo, hi, est_str, lo_str, hi_str), strings kept exactly as written in the file."""
    m = re.fullmatch(r"\s*(-?[\d.]+)\s*\[(-?[\d.]+),\s*(-?[\d.]+)\]\s*", s)
    assert m, f"not an estimate with CI: {s!r}"
    a, b, c = m.groups()
    return float(a), float(b), float(c), a, b, c


def reg(slide, what, shown, source, location):
    LEDGER.append({"slide": slide, "what": what, "shown": str(shown), "source": source, "location": location})
    return shown


def one_dec(x):
    """Minutes from the simulator are stored with full precision; the project rounds them to 1 decimal
    everywhere (poster_numbers.csv). Same rounding here."""
    return f"{x:.1f}"


def load():
    N = {}
    # splits
    sp = {r["split"]: r for r in rows("audit_per_split.csv")}
    N["n"] = {k: int(sp[k]["studies"]) for k in ("train", "val", "test", "shifted")}
    N["total"] = sum(N["n"].values())
    N["prev"] = {k: sp[k]["prevalence_pct"] for k in ("test", "shifted")}
    # headline
    hd = {r["set"]: r for r in rows("sealed_headline.csv")}
    N["auc"] = {k: ci(hd[k]["auc"]) for k in ("internal", "shifted")}
    N["ece"] = {k: ci(hd[k]["ece"]) for k in ("internal", "shifted")}
    N["slope"] = {k: ci(hd[k]["slope"]) for k in ("internal", "shifted")}
    h1 = {r["quantity"]: r["estimate"] for r in rows("sealed_h1.csv")}
    N["drop"] = ci(h1["AUC drop (internal - shifted)"])
    N["ece_rise"] = ci(h1["ECE rise (shifted - internal)"])
    sc = {r["scores"]: r for r in rows("sealed_shift_calibration.csv")}
    cf = sc["cross-fitted Platt on shifted"]
    N["cf_slope"], N["cf_ece"] = ci(cf["slope"]), ci(cf["ece"])
    sd = {r["set"]: r for r in rows("sealed_seed_auc.csv")}
    N["seed_sd"] = {k: sd[k]["sd"] for k in ("internal", "shifted")}
    bl = {r["quantity"]: r["estimate"] for r in rows("sealed_baseline.csv")}
    N["base_auc"] = ci(bl["Metadata baseline AUC (internal test)"])
    N["base_diff"] = ci(bl["Difference (image - baseline)"])
    # H2, main setting
    main = [r for r in rows("h2_sweep.csv") if r["utilization"] == "0.85" and r["readers"] == "2"
            and r["prevalence"] == "0.1" and r["median_read_min"] == "10.0"]
    N["h2"] = [(float(r["auc"]), float(r["mean_diff"]), float(r["ci_low"]), float(r["ci_high"]), r["beats_fifo"] == "True")
               for r in main]
    N["fifo_p95"] = float(main[0]["fifo_bleed_p95"])
    assert len({r["fifo_bleed_p95"] for r in main}) == 1
    be = rows("h2_break_even.csv")
    N["be_main"] = "{:.2f}".format(float(next(r["break_even_auc"] for r in be if r["utilization"] == "0.85" and r["readers"] == "2" and r["prevalence"] == "0.1")))
    vals = [float(r["break_even_auc"]) for r in be]
    N["be_min"], N["be_max"] = f"{min(vals):.2f}", f"{max(vals):.2f}"
    # the "first AUC that beats FIFO" must agree with the saved break-even value
    first = min(a for a, d, lo, hi, ok in N["h2"] if ok)
    assert abs(first - float(N["be_main"])) < 1e-9, (first, N["be_main"])
    # H3
    h3 = rows("h3_main.csv")[0]
    N["h3"] = {k: float(h3[k]) for k in ("B0", "B1", "B2", "L", "L_ci_low", "L_ci_high", "B2_minus_B1")}
    # recipe and calibration (outputs/, written during training on train/validation only)
    rec = json.loads((ROOT / "outputs" / "recipe.json").read_text())
    N["k"], N["seeds"] = rec["k"], len(rec["seeds"])
    # demo card A (validation study, illustrative)
    N["cards"] = rows("demo_match_check.csv")
    return N
