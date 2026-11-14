"""Figures for Findings Part V. Reads the CSVs written by experiments 16-19 and by
../microstructure-research/impact-identification/var_impact.py."""
import os

import _common
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

R = _common.RESULTS
MS = os.path.join(os.path.dirname(os.path.dirname(R)), "microstructure-research", "impact-identification", "results")
BLUE, GOLD, AQUA, RED = "#2F5DA8", "#C9871A", "#1F9E89", "#C2453A"
INK, MUTED, GRID, PALE = "#1E1E1C", "#6B6B66", "#E4E3DE", "#C9C7BE"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": MUTED,
    "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlecolor": INK,
    "legend.frameon": False, "savefig.dpi": 200, "savefig.bbox": "tight",
})


def fig_anchor():
    s = pd.read_csv(f"{R}/16_anchor_audit_summary.csv")["bps per rupee traded"].values
    pub, after6, after5, impact, drift = s
    fig, ax = plt.subplots(figsize=(9.6, 2.9))
    rows = [("Published metric", 0, pub, MUTED, f"{pub:.1f}"),
            ("Bug #6: stale reference\nafter a signal flip", after6, pub - after6, RED, f"-{pub - after6:.1f}"),
            ("Bug #5: reference taken\nbefore the decision", after5, after6 - after5, RED, f"-{after6 - after5:.1f}"),
            ("Price drift on traded shares\n(offset by the untraded ones)", impact, drift, GOLD, f"{drift:.1f}"),
            ("Market impact (a real cost)", 0, impact, BLUE, f"{impact:.1f}")]
    for i, (lab, left, width, col, txt) in enumerate(rows):
        y = len(rows) - 1 - i
        ax.barh(y, width, left=left, color=col, height=0.6)
        ax.text(left + width + 2, y, txt, va="center", fontsize=8.5, color=INK)
    ax.set_yticks(range(len(rows))[::-1], [r[0] for r in rows], fontsize=8.2)
    ax.set_xlim(0, 205); ax.set_xlabel("fill-price metric, constant 5% rule (bps per rupee traded)")
    ax.set_title("What the published 180.9 bps was made of")
    ax.grid(axis="y", visible=False)
    fig.savefig(f"{R}/fig6_anchor_waterfall.png"); plt.close(fig)


def fig_lab():
    d = pd.read_csv(f"{R}/17_single_order_lab.csv")
    worlds = {"A": "A: completes,\nno impact", "B": "B: completes,\nwith impact",
              "C": "C: cancelled by\na coin flip", "D": "D: cancelled\nafter a fall"}
    rules = [("ease-only", RED), ("adaptive", GOLD), ("inverted", AQUA)]
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.6, 3.5), sharey=True)
    x = np.arange(4)
    for k, (rule, col) in enumerate(rules):
        g = d[d.rule == rule].set_index("world").loc[list(worlds)]
        a.bar(x + (k - 1) * 0.26, g["fill_cost_vs_fixed"], 0.24, color=col, label=rule)
        b.bar(x + (k - 1) * 0.26, g["total_cost_vs_fixed"], 0.24, color=col, label=rule,
              yerr=g["total_cost_ci"], ecolor=INK, capsize=2, error_kw=dict(lw=0.8))
    for ax, title in ((a, "(a) Counting only the shares that traded"),
                      (b, "(b) Counting the untraded shares too")):
        ax.axhline(0, color=MUTED, lw=0.9); ax.set_xticks(x, list(worlds.values()), fontsize=7.8)
        ax.set_title(title); ax.grid(axis="x", visible=False)
    a.set_ylabel("cost minus the constant rule's cost\n(bps of the order; + = worse)")
    a.legend(fontsize=8, loc="upper left")
    fig.tight_layout(); fig.savefig(f"{R}/fig7_single_order_lab.png"); plt.close(fig)


def fig_accounting():
    p = pd.read_csv(f"{R}/18_paired_vs_fixed.csv")
    g = p[p.block == "flagship, arrival anchor"].set_index(["variant", "metric"])
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.8, 3.5), gridspec_kw={"width_ratios": [1, 1.35]})
    parts = [("executed_bps", "traded shares:\nprice paid vs\ndecision price", RED),
             ("opportunity_bps", "untraded shares:\nwhat not buying\nthem saved", AQUA),
             ("fees_bps", "fees", BLUE), ("total_bps", "TOTAL", INK)]
    vals = [g.loc[("adaptive", m), "mean_diff"] for m, _, _ in parts]
    a.bar(range(4), vals, color=[c for _, _, c in parts], width=0.62)
    for i, v in enumerate(vals):
        a.text(i, v + (6 if v > 0 else -6), f"{v:+.0f}", ha="center", va="bottom" if v > 0 else "top", fontsize=8.5)
    a.axhline(0, color=MUTED, lw=0.9); a.set_xticks(range(4), [l for _, l, _ in parts], fontsize=7.6)
    a.set_ylim(-230, 215); a.set_ylabel("adaptive minus constant 5%\n(bps of capital; + = costs more)")
    a.set_title("(a) The fill-price loss is cancelled"); a.grid(axis="x", visible=False)

    rules = ["adaptive", "ease-only", "inverted", "ramp-only"]
    comps = [("delay_bps", "price moves while\noff target", GOLD), ("impact_bps", "market impact", BLUE),
             ("fees_bps", "fees", AQUA), ("total_bps", "TOTAL", INK)]
    x = np.arange(len(rules))
    for k, (m, lab, col) in enumerate(comps):
        v = np.array([g.loc[(r, m), "mean_diff"] for r in rules])
        lo = np.array([g.loc[(r, m), "ci_low"] for r in rules]); hi = np.array([g.loc[(r, m), "ci_high"] for r in rules])
        b.bar(x + (k - 1.5) * 0.2, v, 0.19, color=col, label=lab.replace("\n", " "),
              yerr=[v - lo, hi - v], ecolor=INK if col != INK else MUTED, capsize=2, error_kw=dict(lw=0.8))
    b.axhline(0, color=MUTED, lw=0.9); b.set_xticks(x, rules); b.grid(axis="x", visible=False)
    b.set_ylabel("rule minus constant 5% (bps of capital)")
    b.set_ylim(-50, 36)
    b.set_title("(b) What is left is impact and fees"); b.legend(fontsize=7.5, ncol=2, loc="upper right")
    fig.tight_layout(); fig.savefig(f"{R}/fig8_complete_accounting.png"); plt.close(fig)


def fig_speed():
    s = pd.read_csv(f"{R}/19_speed_sweep.csv")
    s = s[s.variant.str.startswith("fixed")].copy()
    s["rate"] = s.variant.str.extract(r"(\d+)").astype(float)
    grid = pd.read_csv(f"{R}/19_edge_capacity_grid.csv")
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(11.6, 3.5))
    for imp, col, lab in [("sqrt C=0.6", BLUE, "square-root impact, C = 0.6"), ("linear 4.1", GOLD, "linear impact, 4.1")]:
        q = s[s.impact == imp].sort_values("rate")
        a.plot(q.rate, q.exec_bps_traded, marker="o", ms=4, lw=2, color=col, label=lab)
        b.plot(q.rate, q.total_bps, marker="o", ms=4, lw=2, color=col, label=lab)
    a.set_title("(a) Fill-price metric: faster looks cheaper"); a.set_ylabel("bps per rupee traded")
    b.set_title("(b) Total cost: lowest at the slow end"); b.set_ylabel("bps of capital")
    a.legend(fontsize=7.5)
    for (rho, cap, col, ls, lab) in [(0.0, 15e6, MUTED, "--", "no edge, large account"),
                                     (0.35, 15e6, GOLD, "-", "strong edge, large account"),
                                     (0.35, 1.5e6, AQUA, "-", "strong edge, small account")]:
        q = grid[(grid.rho == rho) & (grid.capital == cap)].sort_values("rate")
        c.plot(q.rate * 100, q.pnl_pct, marker="o", ms=4, lw=2, color=col, ls=ls, label=lab)
    c.axhline(0, color=MUTED, lw=0.9); c.set_ylim(-9, 6.5); c.legend(fontsize=7.5, loc="upper right")
    c.set_title("(c) Where speed paid: strong edge, small order"); c.set_ylabel("strategy return (%)")
    for ax in (a, b, c):
        ax.set_xlabel("participation rate (% of daily volume)")
    fig.tight_layout(); fig.savefig(f"{R}/fig9_speed.png"); plt.close(fig)


def fig_impact():
    cur = pd.read_csv(f"{MS}/var_response_curves.csv")
    conv = pd.read_csv(f"{MS}/cost_conversion.csv")
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.4, 3.5))
    t = cur["minutes_after"].values[:61]
    coins = [c for c in cur.columns if c != "minutes_after"]
    for cname in coins:
        a.plot(t, cur[cname].values[:61], color=PALE, lw=1)
    med = cur[coins].median(axis=1).values[:61]
    a.plot(t, med, color=BLUE, lw=2.4, label="median of 9 coins")
    a.plot([], [], color=PALE, lw=1, label="each coin")
    a.annotate(f"same minute: {med[0]:.0f}", (0, med[0]), (8, med[0] + 3), fontsize=8, color=INK,
               arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.7))
    a.annotate(f"what stays: {med[-1]:.0f}", (60, med[-1]), (38, med[-1] - 6), fontsize=8, color=INK,
               arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.7))
    a.set_ylim(0, 28); a.set_xlabel("minutes after the buying")
    a.set_ylabel("price response\n(day-volatilities per day's-volume bought)")
    a.set_title("(a) About 40% of the first push fades"); a.legend(fontsize=7.5, loc="upper right")

    phi = np.linspace(0.005, 0.25, 100)
    styles = [(MUTED, "--", "engine as published: C = 0.6"),
              (RED, ":", "Part IV reading: C = 2.28 (too high)"),
              (GOLD, "-", "Part IV converted to a cost: C = 1.52"),
              (BLUE, "-", "linear, 4.1 (daily slope / 2)"),
              (AQUA, "-", "linear, 5.5 (permanent impact / 2)")]
    for (_, row), (col, ls, lab) in zip(conv.iterrows(), styles):
        y = row.engine_coef * (np.sqrt(phi) if row.engine_delta == 0.5 else phi)
        b.plot(phi * 100, y, color=col, ls=ls, lw=2, label=lab)
    b.axvline(5, color=GRID, lw=6, zorder=0)                    # the study's 5% participation
    b.set_xlabel("order size (% of the day's volume)"); b.set_ylabel("average cost paid (day-volatilities)")
    b.set_title("(b) What each impact model charges"); b.legend(fontsize=7.3, loc="upper left")
    b.set_ylim(0, 1.45)
    fig.tight_layout(); fig.savefig(f"{MS}/fig_impact_identification.png"); plt.close(fig)


if __name__ == "__main__":
    fig_anchor(); fig_lab(); fig_accounting(); fig_speed(); fig_impact()
    print("figures written")
