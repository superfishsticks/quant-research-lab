"""The flagship comparison again, with nothing left out.

Parts I-IV judged execution rules by the fill prices of the shares they traded. This
script reruns the same paired Monte Carlo and records the COMPLETE cost of each rule
(src/accounting.py): what the traded shares cost, what the untraded shares cost or
saved, market impact and fees. All in basis points of starting capital, so they add up.

Blocks
  flagship, legacy anchor     the engine exactly as published (must reproduce 17.16 bps)
  flagship, arrival anchor    Bugs #5/#6 fixed
  zero drift, arrival anchor  the theorem's setting: delay cost should be ~0 for every rule
  bracket: ...                calibrated generator, four impact models spanning what the
                              impact-identification study supports
  regime: rho = ...           Part III's momentum sweep (path_mom), arrival anchor

Usage: python experiments/18_complete_accounting.py      (~4 min on 2 cores)
"""
from __future__ import annotations

from multiprocessing import Pool

import _common
import numpy as np
import pandas as pd
from src.accounting import complete_accounting, paired
from regime_paths import path_mom
from src.data import make_path
from src.data_calibrated import make_path_calibrated
from src.engine import Config

RULES = {
    "fixed 5%": dict(mode="fixed", participation=0.05),
    "adaptive": dict(mode="adaptive", participation=0.05, k=4),
    "ease-only": dict(mode="adaptive", participation=0.05, k=4, ramp=False),
    "ramp-only": dict(mode="adaptive", participation=0.05, k=4, ease=False),
    "inverted": dict(mode="inverted", participation=0.05, k=4),
}
# impact models for the bracket: (C, delta). Linear ones are cost = coef x sigma x (q/V).
BRACKET = {
    "sqrt C=0.6 (literature)": (0.6, 0.5),
    "sqrt C=1.5 (Part IV displacement x 2/3)": (1.5, 0.5),
    "linear 4.1 (daily net-flow slope / 2)": (4.1, 1.0),
    "linear 5.5 (VAR permanent impact / 2)": (5.5, 1.0),
}
BLOCKS = [  # name, generator, generator kwargs, anchor, impact (C, delta), n paths
    ("flagship, legacy anchor", "original", {}, "legacy", (0.6, 0.5), 1000),
    ("flagship, arrival anchor", "original", {}, "arrival", (0.6, 0.5), 1000),
    ("zero drift, arrival anchor", "original", {"drift": 0.0}, "arrival", (0.6, 0.5), 1000),
] + [(f"bracket: {k}", "calibrated", {}, "arrival", v, 600) for k, v in BRACKET.items()] \
  + [(f"regime: rho = {rho:+.2f}", "momentum", {"rho": rho}, "arrival", (0.6, 0.5), 400)
     for rho in (-0.20, 0.0, 0.20, 0.35)]
SEED0 = 1000
METRICS = ["exec_bps_traded", "total_bps", "executed_bps", "opportunity_bps", "delay_bps",
           "impact_bps", "fees_bps", "turnover", "pnl_pct"]


def one(args):
    b, seed = args
    name, gen, gkw, anchor, (C, delta), _ = BLOCKS[b]
    if gen == "momentum":
        d = path_mom(8000 + seed, **gkw)                 # Part III's generator (same seeds: 9000+)
    else:
        d = (make_path if gen == "original" else make_path_calibrated)(seed, **gkw)
    out = []
    for rule, kw in RULES.items():
        r = complete_accounting(d, Config(anchor=anchor, impact_c=C, impact_delta=delta, **kw))
        r.update(block=name, seed=seed, variant=rule)
        out.append(r)
    return out


if __name__ == "__main__":
    jobs = [(b, SEED0 + s) for b, blk in enumerate(BLOCKS) for s in range(blk[5])]
    with Pool() as pool:
        res = pool.map(one, jobs, chunksize=20)
    raw = pd.DataFrame([r for rr in res for r in rr])
    assert raw["identity_gap_bps"].abs().max() < 1e-6          # the three parts add up exactly
    raw.drop(columns=["identity_gap_bps"]).round(4).to_csv(f"{_common.RESULTS}/18_complete_accounting_raw.csv", index=False)

    levels = raw.groupby(["block", "variant"], sort=False)[METRICS + ["paper_pnl_pct", "exposure", "paper_exposure"]].mean().reset_index()
    levels.to_csv(f"{_common.RESULTS}/18_levels.csv", index=False)
    pr = []
    for blk, g in raw.groupby("block", sort=False):
        for m in METRICS:
            p = paired(g, m, "fixed 5%"); p.insert(0, "block", blk); pr.append(p)
    pr = pd.concat(pr); pr["significant"] = pr["ci_low"] * pr["ci_high"] > 0
    pr.to_csv(f"{_common.RESULTS}/18_paired_vs_fixed.csv", index=False)

    # regression check on the first 300 paths of the legacy block -- the published number
    g = raw[(raw.block == "flagship, legacy anchor") & (raw.seed < SEED0 + 300)]
    w = g.pivot(index="seed", columns="variant", values="exec_bps_traded")
    d = w["adaptive"] - w["fixed 5%"]; se = d.std(ddof=1) / np.sqrt(len(d))
    print(f"REGRESSION CHECK adaptive vs fixed, legacy, first 300 paths: {d.mean():.2f} "
          f"[{d.mean() - 1.96 * se:.2f}, {d.mean() + 1.96 * se:.2f}]   (published 17.16 [15.60, 18.71])")
    pd.set_option("display.width", 250)
    pr["cell"] = pr.apply(lambda r: f"{r.mean_diff:+.1f}{'*' if r.significant else ' '}", axis=1)
    show = ["exec_bps_traded", "total_bps", "executed_bps", "opportunity_bps", "delay_bps", "impact_bps", "fees_bps", "turnover"]
    for blk, g in pr.groupby("block", sort=False):
        print(f"\n=== {blk}: each rule minus fixed 5%  (* = 95% CI excludes 0) ===")
        print(g.pivot(index="variant", columns="metric", values="cell")[show].to_string())
    print("\nlevels, fixed 5%:")
    print(levels[levels.variant == "fixed 5%"].set_index("block")[show + ["pnl_pct", "paper_pnl_pct"]].round(1).to_string())
