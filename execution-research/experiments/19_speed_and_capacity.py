"""How fast should the order trade? The same question under both metrics.

Part I ranked constant participation rates by fill price and found faster is cheaper
(Retraction #2). Part IV found that with stronger impact a "best speed" appears in the
fill-price metric while P&L still preferred the slowest rate. This script shows why the
two disagreed, using the complete accounting, and asks three things:

  (a) across constant rates, how do the fill-price metric and the total cost move?
  (b) are the "smart" rules any better than a constant rate that trades just as much?
      (each rule is compared with the constant rate that has the same turnover)
  (c) when does trading faster genuinely pay? A grid over the strength of the signal's
      edge (momentum rho) and the size of the account relative to the market.

Usage: python experiments/19_speed_and_capacity.py      (~5 min on 2 cores)
"""
from __future__ import annotations

from multiprocessing import Pool

import _common
import numpy as np
import pandas as pd
from regime_paths import path_mom
from src.accounting import complete_accounting, paired
from src.data import make_path
from src.engine import Config

RATES = (0.01, 0.02, 0.03, 0.05, 0.08, 0.12, 0.16, 0.20, 0.25)
RULES = {
    "adaptive": dict(mode="adaptive", participation=0.05, k=4),
    "ease-only": dict(mode="adaptive", participation=0.05, k=4, ramp=False),
    "inverted": dict(mode="inverted", participation=0.05, k=4),
}
IMPACTS = {"sqrt C=0.6": (0.6, 0.5), "linear 4.1": (4.1, 1.0)}
N, SEED0 = 300, 1000
KEEP = ["exec_bps_traded", "total_bps", "delay_bps", "impact_bps", "fees_bps", "turnover", "pnl_pct", "paper_pnl_pct"]


def cfg_for(variant, imp):
    C, delta = IMPACTS[imp]
    kw = RULES[variant] if variant in RULES else dict(mode="fixed", participation=float(variant))
    return Config(anchor="arrival", impact_c=C, impact_delta=delta, **kw)


def run_a(args):
    seed, imp, variants = args
    d = make_path(seed)
    out = []
    for v in variants:
        r = complete_accounting(d, cfg_for(v, imp))
        out.append({k: r[k] for k in KEEP} | dict(seed=seed, impact=imp, variant=v))
    return out


def run_c(args):
    seed, rho, cap = args
    d = path_mom(9000 + seed - SEED0, rho)
    out = []
    for p in RATES:
        r = complete_accounting(d, Config(anchor="arrival", participation=p, capital=cap))
        out.append({k: r[k] for k in KEEP} | dict(seed=seed, rho=rho, capital=cap, rate=p))
    return out


def mean_turnover(pool, imp, p):
    res = pool.map(run_a, [(SEED0 + s, imp, (p,)) for s in range(N)], chunksize=20)
    return float(np.mean([r[0]["turnover"] for r in res])), res


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    with Pool() as pool:
        # ---------- (a) the sweep -----------------------------------------------------
        variants = tuple(RATES) + tuple(RULES)
        res = pool.map(run_a, [(SEED0 + s, imp, variants) for imp in IMPACTS for s in range(N)], chunksize=10)
        a = pd.DataFrame([r for rr in res for r in rr])
        a["variant"] = a["variant"].map(lambda v: v if isinstance(v, str) else f"fixed {v * 100:.0f}%")
        sweep = a.groupby(["impact", "variant"], sort=False)[KEEP].mean().reset_index()
        cis = []
        for imp, g in a.groupby("impact", sort=False):
            p = paired(g, "total_bps", "fixed 5%")
            p.insert(0, "impact", imp); cis.append(p)
        sweep = sweep.merge(pd.concat(cis)[["impact", "variant", "mean_diff", "ci_low", "ci_high"]]
                            .rename(columns={"mean_diff": "total_vs_fixed5", "ci_low": "total_vs_fixed5_lo",
                                             "ci_high": "total_vs_fixed5_hi"}), on=["impact", "variant"], how="left")
        sweep.to_csv(f"{_common.RESULTS}/19_speed_sweep.csv", index=False)
        print("(a) constant rates and rules, arrival anchor, flagship paths\n")
        print(sweep.round(1).to_string(index=False))

        # ---------- (b) turnover-matched comparison ------------------------------------
        rows = []
        for imp in IMPACTS:
            for rule in RULES:
                g_rule = a[(a.impact == imp) & (a.variant == rule)].set_index("seed")
                target = g_rule["turnover"].mean()
                lo, hi = 0.02, 0.05                      # every rule here trades less than fixed 5%
                for _ in range(12):                      # bisection on the constant rate
                    mid = (lo + hi) / 2
                    t, res_mid = mean_turnover(pool, imp, mid)
                    lo, hi = (mid, hi) if t < target else (lo, mid)
                m = pd.DataFrame([r[0] for r in res_mid]).set_index("seed")
                diff = (g_rule["total_bps"] - m["total_bps"]).dropna()
                se = diff.std(ddof=1) / np.sqrt(len(diff))
                dfp = (g_rule["exec_bps_traded"] - m["exec_bps_traded"]).dropna()
                rows.append(dict(impact=imp, rule=rule, rule_turnover=target, matched_rate_pct=mid * 100,
                                 matched_turnover=m["turnover"].mean(),
                                 total_rule=g_rule["total_bps"].mean(), total_matched=m["total_bps"].mean(),
                                 total_diff=diff.mean(), ci_low=diff.mean() - 1.96 * se, ci_high=diff.mean() + 1.96 * se,
                                 fill_price_diff=dfp.mean(),
                                 fill_price_ci=1.96 * dfp.std(ddof=1) / np.sqrt(len(dfp))))
        b = pd.DataFrame(rows)
        b.to_csv(f"{_common.RESULTS}/19_turnover_matched.csv", index=False)
        print("\n(b) each rule against the constant rate with the same turnover\n")
        print(b.round(2).to_string(index=False))

        # ---------- (c) edge x capacity grid -------------------------------------------
        jobs = [(SEED0 + s, rho, cap) for rho in (0.0, 0.2, 0.35) for cap in (1.5e6, 5e6, 15e6) for s in range(N)]
        res = pool.map(run_c, jobs, chunksize=10)
        c = pd.DataFrame([r for rr in res for r in rr])
        grid = c.groupby(["rho", "capital", "rate"])[["total_bps", "pnl_pct", "paper_pnl_pct", "delay_bps", "impact_bps", "fees_bps"]].mean().reset_index()
        # is the best rate really better than the slowest and the fastest? paired CI on P&L
        ci = []
        for (rho, cap), g in c.groupby(["rho", "capital"]):
            w = g.pivot(index="seed", columns="rate", values="pnl_pct")
            best = w.mean().idxmax()
            for other in (RATES[0], RATES[-1]):
                if other == best:
                    continue
                dd = (w[best] - w[other]).dropna(); se = dd.std(ddof=1) / np.sqrt(len(dd))
                ci.append(dict(rho=rho, capital=cap, best_rate_pct=best * 100, compared_with_pct=other * 100,
                               pnl_gain_pp=dd.mean(), ci_low=dd.mean() - 1.96 * se, ci_high=dd.mean() + 1.96 * se))
        grid.to_csv(f"{_common.RESULTS}/19_edge_capacity_grid.csv", index=False)
        pd.DataFrame(ci).to_csv(f"{_common.RESULTS}/19_edge_capacity_best.csv", index=False)
        print("\n(c) mean P&L (%) by momentum (rho), capital and constant rate\n")
        print(grid.pivot_table(index=["rho", "capital"], columns="rate", values="pnl_pct").round(2).to_string())
        print(pd.DataFrame(ci).round(2).to_string(index=False))
