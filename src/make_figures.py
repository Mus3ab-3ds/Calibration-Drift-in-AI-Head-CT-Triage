"""Poster figures from saved results. No new numbers are computed here.

Figure 1: H2 break-even chart - change in bleed P95 wait versus FIFO, by synthetic AUC.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / ".pydeps")]

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

RESULTS = ROOT / "results"
# Default palette slots 1-3 (dataviz reference palette), light surface; ink tokens for text.
SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
SERIES = [("0.60", "#2a78d6", "-"), ("0.85", "#eb6834", "--"), ("0.95", "#1baf7a", ":")]


def break_even_chart():
    s = pd.read_csv(RESULTS / "h2_sweep.csv")
    s = s[(s.readers == 2) & (s.prevalence == 0.10)].copy()
    # Index to a common base: change as a percent of the FIFO wait at the same load, so loads with
    # very different absolute waits share one axis. Same numbers as h2_sweep.csv, rescaled.
    for c in ("mean_diff", "ci_low", "ci_high"):
        s[c + "_pct"] = 100 * s[c] / s.fifo_bleed_p95
    real = pd.read_csv(RESULTS / "sealed_headline.csv").set_index("set")
    auc_int = float(real.loc["internal", "auc"].split()[0])
    auc_shift = float(real.loc["shifted", "auc"].split()[0])

    fig, ax = plt.subplots(figsize=(10, 6.2), dpi=150, facecolor=SURFACE)
    ax.set_facecolor(SURFACE)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color(INK2)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.axhline(0, color=INK2, linewidth=1.2)
    ax.text(0.995, 3, "No change vs first-come, first-served", color=INK2, fontsize=10, va="bottom", ha="right")

    for util, color, style in SERIES:
        d = s[s.utilization == float(util)].sort_values("auc")
        ax.fill_between(d.auc, d.ci_low_pct, d.ci_high_pct, color=color, alpha=0.15, linewidth=0)
        ax.plot(d.auc, d.mean_diff_pct, color=color, linestyle=style, linewidth=2, marker="o", markersize=5,
                markeredgecolor=SURFACE, markeredgewidth=1.2, label=f"Reader load {util}")
        last = d.iloc[-1]
        ax.text(last.auc + 0.006, last.mean_diff_pct, f"load {util}", color=INK, fontsize=10, va="center")

    main = s[s.utilization == 0.85].sort_values("auc")
    be = main[main.auc == 0.60].iloc[0]
    ax.annotate("Break-even AUC 0.60 (load 0.85)", xy=(be.auc, be.mean_diff_pct), xytext=(0.615, 38),
                fontsize=10, color=INK, arrowprops=dict(arrowstyle="-", color=INK2, linewidth=1))
    for x, name, y in ((auc_shift, f"Other scanners AUC {auc_shift:.2f}", 52), (auc_int, f"Toshiba test AUC {auc_int:.2f}", 64)):
        ax.axvline(x, color=INK2, linewidth=1, linestyle=(0, (2, 3)), ymax=0.93)
        ax.text(x, y, name, ha="center", va="center", fontsize=9.5, color=INK,
                bbox=dict(boxstyle="round,pad=0.25", facecolor=SURFACE, edgecolor="none"))

    ax.set_xlim(0.49, 1.06)
    ax.set_ylim(-100, 72)
    ax.set_xlabel("AI ranking quality (AUC)", color=INK, fontsize=11)
    ax.set_ylabel("Change in slowest-5% bleed wait vs FIFO (%)\nbelow 0 = bleeds read sooner", color=INK, fontsize=11)
    ax.tick_params(colors=INK2)
    fig.suptitle("Below an AUC of about 0.60, sorting by AI score does not help bleeds", x=0.07, ha="left", fontsize=14, color=INK, weight="bold")
    ax.set_title("Simulated reading queue, 2 readers, 10% bleeds, 50 paired runs; bands are 95% CIs.\n"
                 "Synthetic scores and assumed hospital numbers. Real model AUCs are marked for reference.", loc="left", fontsize=9.5, color=INK2)
    ax.legend(loc="lower left", frameon=False, fontsize=10, labelcolor=INK)
    fig.tight_layout()
    for ext in ("png", "svg"):
        fig.savefig(RESULTS / f"fig_h2_break_even.{ext}", dpi=300, facecolor=SURFACE)
    # Table view of the plotted values, for accessibility and the poster numbers file.
    s[s.utilization.isin([0.60, 0.85, 0.95])][["utilization", "auc", "fifo_bleed_p95", "mean_diff", "ci_low", "ci_high", "mean_diff_pct", "beats_fifo"]].round(2).to_csv(
        RESULTS / "fig_h2_break_even_table.csv", index=False)


if __name__ == "__main__":
    break_even_chart()
    print("saved results/fig_h2_break_even.png and .svg")
