"""Figures for Findings Part IV (the four closing studies).

Reads the result CSVs written by:
  ../microstructure-research/ofi-breadth/ofi_breadth.py
  ../microstructure-research/impact-calibration/calibrate_impact.py
  experiments/13_check_calibrated_generator.py
  experiments/14_rerun_under_real_assumptions.py
"""
import os

import _common
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(_common.RESULTS))
MS = os.path.join(REPO, "microstructure-research")
BLUE, GOLD, AQUA, RED = "#2F5DA8", "#C9871A", "#1F9E89", "#C2453A"
INK, MUTED, GRID = "#1E1E1C", "#6B6B66", "#E4E3DE"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": MUTED,
    "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlecolor": INK,
    "legend.frameon": False, "savefig.dpi": 200, "savefig.bbox": "tight",
})


def fig_ofi_breadth():
    s1 = pd.read_csv(os.path.join(MS, "ofi-breadth/results/spec1_published_model_9pairs.csv"))
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 3.6), gridspec_kw={"width_ratios": [1.5, 1]})
    y = np.arange(len(s1))[::-1]
    names = s1["symbol"].str.replace("USDT", "")
    for yy, ti, to in zip(y, s1["t_in"], s1["t_oos"]):
        a.plot([ti, to], [yy, yy], color=GRID, lw=2, zorder=1)
    a.scatter(s1["t_in"], y, s=46, facecolor="white", edgecolor=BLUE, lw=1.6, zorder=3, label="first 70% (in-sample)")
    a.scatter(s1["t_oos"], y, s=46, color=GOLD, zorder=3, label="last 30% (out-of-sample)")
    for x in (1.96, 2.77):
        for sgn in (-1, 1):
            a.axvline(sgn * x, color=MUTED if x < 2 else RED, lw=0.9, ls=":" if x < 2 else "--")
    a.text(-1.90, y.max() + 0.55, "|t| 1.96: bar for one test", color=MUTED, fontsize=7.2)
    a.text(-3.5, y.max() + 0.55, "2.77: bar for 9", color=RED, fontsize=7.2)
    a.set_yticks(y, names); a.set_xlabel("t-statistic of the OFI coefficient")
    a.set_ylim(-1.9, y.max() + 1.1); a.set_xlim(-3.6, 3.6)
    a.set_title("(a) Same test on 9 pairs: 0 survive out-of-sample")
    a.legend(loc="lower center", fontsize=7.5, ncol=2)

    move = s1["pred_move_bps"].abs()
    b.barh(y, move, color=BLUE, height=0.55)
    b.axvline(15, color=RED, lw=1.2, ls="--")
    b.text(14.6, y.max() + 0.55, "round-trip fee 15 bps", color=RED, fontsize=7.5, ha="right")
    for yy, m in zip(y, move):
        b.text(m + 0.25, yy, f"{m:.2f}", va="center", fontsize=7, color=INK)
    b.set_yticks(y, names); b.set_xlim(0, 16); b.set_ylim(-1.9, y.max() + 1.1)
    b.set_xlabel("predicted next-minute move, top-decile OFI (bps)")
    b.set_title("(b) Even the best minutes move < 0.4 bps")
    fig.savefig(os.path.join(MS, "ofi-breadth/results/fig_ofi_breadth.png")); plt.close(fig)


def fig_impact():
    w = pd.read_csv(os.path.join(MS, "impact-calibration/results/impact_windows.csv"))
    r = pd.read_csv(os.path.join(MS, "impact-calibration/results/impact_fit_by_window.csv"))
    d = w[w["T"] == 1440]
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(11.5, 3.5))
    a.scatter(d["x"], d["y"], s=10, color=BLUE, alpha=0.35, lw=0, label="one asset-day")
    bins = pd.qcut(d["x"], 10)
    bm = d.groupby(bins, observed=True)[["x", "y"]].mean()
    a.scatter(bm["x"], bm["y"], s=34, color=INK, zorder=4, label="average of each tenth")
    xx = np.linspace(-0.2, 0.2, 400)
    a.plot(xx, 0.6 * np.sign(xx) * np.sqrt(abs(xx)), color=RED, lw=1.8, ls="--", label="engine C = 0.6")
    c05 = r.loc[r["T_min"] == 1440, "C_sqrt"].iloc[0]
    a.plot(xx, c05 * np.sign(xx) * np.sqrt(abs(xx)), color=GOLD, lw=2, label=f"fitted C = {c05:.2f}")
    a.set_xlabel("net buying / day's volume  (Q/V)"); a.set_ylabel("day's move / day's volatility")
    a.set_title("(a) Daily: 9 assets x 26 days"); a.legend(fontsize=7, loc="upper left")
    a.set_xlim(-0.2, 0.2); a.set_xticks([-0.2, -0.1, 0, 0.1, 0.2])

    a2 = r.dropna(subset=["C_sqrt_lo"])
    b.plot(r["T_min"], r["C_sqrt"], color=GOLD, marker="o", lw=2, ms=5)
    b.errorbar(a2["T_min"], a2["C_sqrt"], yerr=[a2["C_sqrt"] - a2["C_sqrt_lo"], a2["C_sqrt_hi"] - a2["C_sqrt"]],
               fmt="none", ecolor=INK, capsize=3, lw=1)
    b.axhline(0.6, color=RED, ls="--", lw=1.2); b.text(1.1, 0.68, "engine assumes 0.6", color=RED, fontsize=7.5)
    b.set_xscale("log"); b.set_xticks([1, 5, 15, 60, 240, 1440], ["1m", "5m", "15m", "1h", "4h", "1d"])
    b.set_ylim(0, 3); b.set_ylabel("C (square-root form)"); b.set_xlabel("window length")
    b.set_title("(b) Impact constant grows with window")

    ok = r[r["T_min"] <= 60]
    c.fill_between(ok["T_min"], ok["st_delta_p05"], ok["st_delta_p95"], color=GRID, label="self-test: 90% range\nwhen true shape = 0.5")
    c.plot(ok["T_min"], ok["delta"], color=BLUE, marker="o", lw=2, ms=5, label="fitted shape on real data")
    a6 = r[r["T_min"] == 60].iloc[0]
    c.errorbar([60], [a6["delta"]], yerr=[[a6["delta"] - a6["delta_lo"]], [a6["delta_hi"] - a6["delta"]]],
               fmt="none", ecolor=INK, capsize=3)
    c.axhline(0.5, color=RED, ls="--", lw=1.1); c.axhline(1.0, color=MUTED, ls=":", lw=1.1)
    c.text(1.1, 0.455, "square root (engine)", color=RED, fontsize=7); c.text(1.1, 1.02, "straight line", color=MUTED, fontsize=7)
    c.set_xscale("log"); c.set_xticks([1, 5, 15, 60], ["1m", "5m", "15m", "1h"]); c.set_ylim(0.3, 1.1)
    c.set_xlabel("window length"); c.set_ylabel("shape exponent  delta")
    c.set_title("(c) Shape drifts toward a line"); c.legend(fontsize=7, loc="lower right")
    fig.tight_layout(); fig.savefig(os.path.join(MS, "impact-calibration/results/fig_impact.png")); plt.close(fig)


def fig_generator():
    g = pd.read_csv(os.path.join(_common.RESULTS, "13_generator_check.csv")).iloc[:5]
    labels = ["direction\n(return ACF)", "volatility clustering\n(|return| ACF)", "volume persistence\n(log-volume ACF)",
              "volume-volatility link\ncorr(log V, |r|)", "volume spread\nsd(log V)"]
    fig, ax = plt.subplots(figsize=(9.5, 3.2))
    x = np.arange(len(g))
    for i, row in g.iterrows():
        ax.add_patch(plt.Rectangle((i - 0.42, row.real_low), 0.84, row.real_high - row.real_low,
                                   color="#E9E6DA", zorder=0, lw=0))
    ax.bar(x - 0.17, g["original"], 0.3, color=MUTED, label="original generator (iid volume)")
    ax.bar(x + 0.17, g["calibrated"], 0.3, color=BLUE, label="calibrated generator")
    for xi, v in zip(x - 0.17, g["original"]):
        ax.text(xi, max(v, 0) + 0.012, f"{v:.2f}", ha="center", fontsize=7, color=INK)
    for xi, v in zip(x + 0.17, g["calibrated"]):
        ax.text(xi, max(v, 0) + 0.012, f"{v:.2f}", ha="center", fontsize=7, color=INK)
    ax.add_patch(plt.Rectangle((0, 0), 0, 0, color="#E9E6DA", label="range measured on real stocks"))
    ax.set_xticks(x, labels, fontsize=7.8); ax.axhline(0, color=MUTED, lw=0.8)
    ax.set_ylim(-0.1, 0.72); ax.legend(fontsize=7.5, loc="upper left", ncol=3)
    ax.set_title("Calibrated generator lands inside every real range (300 fresh paths, median)")
    fig.savefig(os.path.join(_common.RESULTS, "fig4_generator_check.png")); plt.close(fig)


def fig_rerun():
    s = pd.read_csv(os.path.join(_common.RESULTS, "14_rerun_paired_summary.csv"))
    sw = pd.read_csv(os.path.join(_common.RESULTS, "14_sweep_summary.csv"))
    order = ["C=0.6 sqrt (published)", "C=1.0 sqrt", "C=2.28 sqrt (Study B)",
             "C=2.76 sqrt (Study B upper)", "linear lam=8.27 (Study B)"]
    short = ["C=0.6\n(old)", "C=1.0", "C=2.28\n(real)", "C=2.76\n(real hi)", "linear\n(real)"]
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(11.5, 3.6))
    t = s[(s.generator == "calibrated") & (s.metric == "shortfall_bps")]
    x = np.arange(len(order))
    for off, var, col in [(-0.13, "adaptive k=4", RED), (0.13, "inverted k=4", AQUA)]:
        q = t[t.variant == var].set_index("impact").loc[order]
        a.errorbar(x + off, q["diff_vs_fixed5"], yerr=[q["diff_vs_fixed5"] - q["ci_low"], q["ci_high"] - q["diff_vs_fixed5"]],
                   fmt="o", color=col, ms=6, capsize=3, label=var.replace(" k=4", " rule"))
    a.axhline(0, color=MUTED, lw=0.9); a.set_xticks(x, short, fontsize=7.5)
    a.set_ylabel("extra cost vs constant 5% (bps)\n(+ = worse prices)"); a.legend(fontsize=7.5)
    a.set_title("(a) Verdict holds at every impact level")

    for imp, col, lab, ls in [("C=0.6 sqrt (published)", MUTED, "C=0.6 (old assumption)", "--"),
                              ("C=2.28 sqrt (Study B)", GOLD, "C=2.28 (real, square root)", "-"),
                              ("linear lam=8.27 (Study B)", BLUE, "linear (real)", "-")]:
        q = sw[(sw.generator == "calibrated") & (sw.impact == imp)].sort_values("participation")
        b.plot(q["participation"], q["shortfall_bps"], marker="o", color=col, lw=2, ms=4, label=lab, ls=ls)
        k = q["shortfall_bps"].idxmin()
        b.scatter([q.loc[k, "participation"]], [q.loc[k, "shortfall_bps"]], s=110, facecolor="none", edgecolor=INK, lw=1.3, zorder=5)
        c.plot(q["participation"], q["pnl_pct"], marker="o", color=col, lw=2, ms=4, label=lab, ls=ls)
    b.set_xlabel("participation rate (% of daily volume)"); b.set_ylabel("execution cost (bps)")
    b.set_title("(b) Real impact creates a 'best speed'"); b.legend(fontsize=7.5)
    c.axhline(0, color=MUTED, lw=0.9)
    c.set_xlabel("participation rate (% of daily volume)"); c.set_ylabel("strategy return over 300 days (%)")
    c.set_title("(c) ...but P&L still wants the slowest")
    fig.tight_layout(); fig.savefig(os.path.join(_common.RESULTS, "fig5_rerun_real_assumptions.png")); plt.close(fig)


if __name__ == "__main__":
    fig_ofi_breadth(); fig_impact(); fig_generator(); fig_rerun()
    print("figures written")
