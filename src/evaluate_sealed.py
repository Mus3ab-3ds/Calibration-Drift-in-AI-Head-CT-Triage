"""One-time scoring of the two sealed sets: Toshiba internal test and the non-Toshiba shifted set.

Follows PREREGISTRATION.md: headline metrics with study-level bootstrap CIs, per-seed AUC table,
H1 test, metadata baseline comparison, pooled within-group AUC, prior-shift baseline, and
cross-fitted Platt recalibration on the shifted set. Writes a lock file and refuses to run twice.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / ".pydeps")]

import numpy as np
import pandas as pd
import torch
import yaml
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder

from metrics import all_metrics, apply_platt, bootstrap, fit_platt
from train_head import TopKHead, select_slabs

CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
OUT, RESULTS = ROOT / "outputs", ROOT / "results"
LOCK = OUT / "SEALED_SCORED.lock"
N_BOOT, SEED = CFG["baseline"]["n_boot"], CFG["seed"]
THICK_BINS = [0, 1.0, 1.5, 2.5, 3.5, 100]
THICK_NAMES = ["<1 mm", "1 to <1.5 mm", "1.5 to <2.5 mm", "2.5 to <3.5 mm", ">=3.5 mm"]


def check_ready():
    if LOCK.exists():
        raise SystemExit(f"STOP: sealed sets were already scored ({LOCK.read_text().strip()}). Scoring twice breaks the seal.")
    pre = (ROOT / "PREREGISTRATION.md").read_text(encoding="utf-8")
    if "CONFIRMED" not in pre or "[CONFIRM" in pre:
        raise SystemExit("STOP: PREREGISTRATION.md is not confirmed or has open items")


def scan_meta():
    """Settings of the chosen series per study, from the full conversion log."""
    log = pd.read_csv(ROOT / "data/full_run/preprocess_log.csv").set_index("study_uid")
    m = pd.DataFrame(index=log.index)
    m["model"] = log.ManufacturerModelName.fillna("unknown").astype(str)
    m["kernel"] = log.ConvolutionKernel.fillna("").astype(str).replace("", "unknown")
    m["thickness"] = log.thickness_used.astype(float)
    m["thick_group"] = pd.cut(m.thickness, THICK_BINS, labels=THICK_NAMES, right=False).astype(str)
    m["group"] = m.model + " | " + m.kernel + " | " + m.thick_group
    return m


def head_logits(uids):
    """Mean of the 3 seed logits per study, plus each seed's logits."""
    recipe = json.loads((OUT / "recipe.json").read_text())
    out = pd.DataFrame(index=uids)
    for s in recipe["seeds"]:
        ck = torch.load(OUT / f"head_seed{s}.pt", weights_only=False)
        model = TopKHead(len(ck["mean"]), ck["k"])
        model.load_state_dict(ck["state"])
        model.eval()
        vals = []
        with torch.no_grad():
            for u in uids:
                f = np.load(ROOT / "data/features" / f"{u}.npz")
                keep = select_slabs(f["tissue"], recipe["threshold"], recipe["max_slabs"])
                x = torch.from_numpy((f["features"][keep].astype(np.float32) - ck["mean"]) / ck["std"])
                vals.append(model([x]).item())
        out[f"seed{s}"] = vals
    out["logit"] = out[[f"seed{s}" for s in recipe["seeds"]]].mean(axis=1)
    return out, recipe


def fmt(t):
    return f"{t[0]:.3f} [{t[1]:.3f}, {t[2]:.3f}]"


def pooled_within_group_auc(y, p, groups):
    """Chance a bleed outscores a normal, counting only pairs in the same group."""
    conc = pairs = 0.0
    for g in np.unique(groups):
        m = groups == g
        pos, neg = p[m & (y == 1)], p[m & (y == 0)]
        if len(pos) and len(neg):
            diff = pos[:, None] - neg[None, :]
            conc += (diff > 0).sum() + 0.5 * (diff == 0).sum()
            pairs += diff.size
    return conc / pairs if pairs else np.nan


def boot_stat(fn, n, rng, n_boot=N_BOOT):
    vals = []
    while len(vals) < n_boot:
        i = rng.integers(0, n, n)
        v = fn(i)
        if v is not None and np.isfinite(v):
            vals.append(v)
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def safe_auc(y, p):
    return roc_auc_score(y, p) if 0 < y.sum() < len(y) else None


def baseline_scores(meta, splits):
    """Metadata-only baseline, fitted on Toshiba train, scored on the internal test."""
    tr = splits[splits.split == "train"]
    te = splits[splits.split == "test"]
    cols_cat, cols_num = ["model", "kernel"], ["thickness"]
    prep = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore"), cols_cat), ("num", SimpleImputer(strategy="median"), cols_num)])
    model = make_pipeline(prep, LogisticRegression(max_iter=2000, random_state=SEED))
    model.fit(meta.loc[tr.study_uid, cols_cat + cols_num], tr.hemorrhage)
    return pd.Series(model.predict_proba(meta.loc[te.study_uid, cols_cat + cols_num])[:, 1], index=te.study_uid.values)


def main():
    check_ready()
    splits = pd.read_csv(ROOT / CFG["paths"]["splits"])
    meta = scan_meta()
    platt = json.loads((OUT / "platt.json").read_text())
    ab = (platt["scale"], platt["bias"])
    sets = {"internal": splits[splits.split == "test"], "shifted": splits[splits.split == "shifted"]}
    LOCK.write_text(f"scored on {pd.Timestamp.now().isoformat(timespec='seconds')}")
    rng = np.random.default_rng(SEED)
    lines = ["# Sealed results", "", f"Scored once on {pd.Timestamp.now():%Y-%m-%d %H:%M}. Recipe: {json.dumps(json.loads((OUT / 'recipe.json').read_text()))}", ""]

    scored, headline, seed_rows = {}, [], []
    for name, d in sets.items():
        lg, recipe = head_logits(list(d.study_uid))
        lg["hemorrhage"] = d.set_index("study_uid").hemorrhage
        lg["p"] = apply_platt(lg.logit, ab)
        lg.to_csv(OUT / f"logits_{name}.csv")
        scored[name] = lg
        y = lg.hemorrhage.to_numpy()
        m = bootstrap(y, lg.p.to_numpy(), N_BOOT, SEED)
        headline.append({"set": name, "studies": len(y), "bleeds": int(y.sum()), "bleed_pct": round(100 * y.mean(), 1), **{k: fmt(v) for k, v in m.items()}})
        aucs = [roc_auc_score(y, lg[f"seed{s}"]) for s in recipe["seeds"]]
        seed_rows.append({"set": name, **{f"seed{s}_auc": round(a, 3) for s, a in zip(recipe["seeds"], aucs)},
                          "min": round(min(aucs), 3), "max": round(max(aucs), 3), "sd": round(float(np.std(aucs)), 3), "ensemble_auc": round(roc_auc_score(y, lg.logit), 3)})
    headline = pd.DataFrame(headline)
    seeds = pd.DataFrame(seed_rows)
    headline.to_csv(RESULTS / "sealed_headline.csv", index=False)
    seeds.to_csv(RESULTS / "sealed_seed_auc.csv", index=False)

    # H1: internal minus shifted AUC; shifted minus internal ECE and Brier. Unpaired bootstrap.
    a, b = scored["internal"], scored["shifted"]
    ya, pa, yb, pb = a.hemorrhage.to_numpy(), a.p.to_numpy(), b.hemorrhage.to_numpy(), b.p.to_numpy()
    point = {k: all_metrics(yb, pb)[k] - all_metrics(ya, pa)[k] for k in ("auc", "ece", "brier")}
    draws = {k: [] for k in point}
    while len(draws["auc"]) < N_BOOT:
        i, j = rng.integers(0, len(ya), len(ya)), rng.integers(0, len(yb), len(yb))
        if 0 < ya[i].sum() < len(ya) and 0 < yb[j].sum() < len(yb):
            ma, mb = all_metrics(ya[i], pa[i]), all_metrics(yb[j], pb[j])
            for k in draws:
                draws[k].append(mb[k] - ma[k])
    ci = {k: (float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))) for k, v in draws.items()}
    auc_drop = (-point["auc"], -ci["auc"][1], -ci["auc"][0])
    h1 = auc_drop[1] > 0 and (ci["ece"][0] > 0 or ci["brier"][0] > 0)
    h1_table = pd.DataFrame([
        {"quantity": "AUC drop (internal - shifted)", "estimate": fmt(auc_drop)},
        {"quantity": "ECE rise (shifted - internal)", "estimate": fmt((point["ece"], *ci["ece"]))},
        {"quantity": "Brier rise (shifted - internal)", "estimate": fmt((point["brier"], *ci["brier"]))},
    ])
    h1_table.to_csv(RESULTS / "sealed_h1.csv", index=False)

    # Metadata baseline vs image model on the internal test, paired bootstrap.
    base = baseline_scores(meta, splits).reindex(a.index)
    pi, pbse = a.logit.to_numpy(), base.to_numpy()
    diff_point = roc_auc_score(ya, pi) - roc_auc_score(ya, pbse)

    def diff_fn(i):
        if not 0 < ya[i].sum() < len(ya):
            return None
        return roc_auc_score(ya[i], pi[i]) - roc_auc_score(ya[i], pbse[i])
    diff_ci = boot_stat(diff_fn, len(ya), rng)
    groups = meta.loc[a.index, "group"].to_numpy()
    pw_point = pooled_within_group_auc(ya, pi, groups)
    pw_ci = boot_stat(lambda i: pooled_within_group_auc(ya[i], pi[i], groups[i]), len(ya), rng)
    base_ci = boot_stat(lambda i: safe_auc(ya[i], pbse[i]), len(ya), rng)
    conds = [diff_point >= 0.05, diff_ci[0] > 0, pw_ci[0] > 0.50]
    if all(conds):
        verdict = "the image model clearly beats the metadata baseline."
    elif diff_point > 0:
        verdict = "the image model scored higher, but this study does not show it clearly beats scan settings alone."
    else:
        verdict = "the image model did not beat scan settings alone."
    overall_auc = roc_auc_score(ya, pi)
    flag_settings = overall_auc - pw_point > 0.05
    base_table = pd.DataFrame([
        {"quantity": "Image model AUC (internal test)", "estimate": f"{overall_auc:.3f}"},
        {"quantity": "Metadata baseline AUC (internal test)", "estimate": fmt((roc_auc_score(ya, pbse), *base_ci))},
        {"quantity": "Difference (image - baseline)", "estimate": fmt((diff_point, *diff_ci))},
        {"quantity": "Pooled within-group AUC", "estimate": fmt((pw_point, *pw_ci))},
        {"quantity": "Conditions met (diff >= 0.05, diff CI > 0, pooled CI > 0.50)", "estimate": str(conds)},
    ])
    base_table.to_csv(RESULTS / "sealed_baseline.csv", index=False)

    # Single groups: descriptive only, at least 5 of each class in the internal test.
    def group_rows(keys, level):
        rows = []
        for g in np.unique(keys):
            m = keys == g
            nb, nn = int(ya[m].sum()), int((1 - ya[m]).sum())
            if nb >= 5 and nn >= 5:
                yy, pp = ya[m], pi[m]
                c = boot_stat(lambda i: safe_auc(yy[i], pp[i]), len(yy), rng)
                rows.append({"level": level, "group": g, "bleeds": nb, "normals": nn, "auc": fmt((roc_auc_score(yy, pp), *c))})
            else:
                rows.append({"level": level, "group": g, "bleeds": nb, "normals": nn, "auc": "not evaluable"})
        return rows
    single = group_rows(groups, "model | kernel | thickness")
    if sum(r["auc"] != "not evaluable" for r in single) < 2:
        single += group_rows(meta.loc[a.index, "kernel"].to_numpy(), "kernel")
        single += group_rows(meta.loc[a.index, "model"].to_numpy(), "model")
    single = pd.DataFrame(single)
    single.to_csv(RESULTS / "sealed_single_groups.csv", index=False)

    # Shifted-set calibration: raw, oracle prior-shift, cross-fitted Platt.
    val_prev = splits[splits.split == "val"].hemorrhage.mean()
    shift_prev = yb.mean()
    lb = b.logit.to_numpy()
    cal_logit = ab[0] * lb + ab[1]
    prior = 1 / (1 + np.exp(-(cal_logit + np.log(shift_prev / (1 - shift_prev)) - np.log(val_prev / (1 - val_prev)))))
    cross = np.zeros(len(yb))
    for fit_idx, score_idx in StratifiedKFold(5, shuffle=True, random_state=SEED).split(lb, yb):
        cross[score_idx] = apply_platt(lb[score_idx], fit_platt(lb[fit_idx], yb[fit_idx]))
    np.save(OUT / "shifted_crossfit_p.npy", cross)
    cal_rows = []
    for nm, p in (("raw (validation Platt)", pb), ("prior-shift corrected (oracle)", prior), ("cross-fitted Platt on shifted", cross)):
        m = bootstrap(yb, p, N_BOOT, SEED)
        cal_rows.append({"scores": nm, **{k: fmt(v) for k, v in m.items() if k in ("auc", "ece", "brier", "slope", "intercept")}})
    cal = pd.DataFrame(cal_rows)
    cal.to_csv(RESULTS / "sealed_shift_calibration.csv", index=False)

    # Per maker on the shifted set: descriptive only.
    maker = splits.set_index("study_uid").maker
    mk_rows = []
    for mk in sorted(maker.loc[b.index].unique()):
        m = (maker.loc[b.index] == mk).to_numpy()
        yy, pp = yb[m], b.logit.to_numpy()[m]
        c = boot_stat(lambda i: safe_auc(yy[i], pp[i]), len(yy), rng)
        mk_rows.append({"maker": mk, "studies": int(m.sum()), "bleeds": int(yy.sum()), "auc": fmt((roc_auc_score(yy, pp), *c))})
    makers = pd.DataFrame(mk_rows)
    makers.to_csv(RESULTS / "sealed_shift_by_maker.csv", index=False)

    def md(df):
        head = "| " + " | ".join(map(str, df.columns)) + " |\n|" + "---|" * len(df.columns)
        return "\n".join([head, *["| " + " | ".join(map(str, r)) + " |" for r in df.itertuples(index=False)]])
    lines += ["## Headline (3-seed mean logit, Platt from validation)", md(headline), "",
              "## AUC per seed", md(seeds), "",
              f"## H1: {'SUPPORTED' if h1 else 'NOT SUPPORTED'}", md(h1_table), "",
              "## Metadata baseline (internal test)", md(base_table), "", f"Verdict: {verdict}",
              f"Pooled within-group AUC is {'more' if flag_settings else 'not more'} than 0.05 below the overall AUC.", "",
              "## Single groups (descriptive only)", md(single), "",
              "## Shifted-set calibration", md(cal), "",
              "## Shifted set by maker (descriptive only)", md(makers), ""]
    (RESULTS / "sealed_results.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
