"""Study D: does the flagship verdict survive realistic assumptions?

Reruns the paired 300-path Monte Carlo of experiments/05_monte_carlo.py under
2 generators x 5 impact models, on BOTH metrics (shortfall and P&L), plus the
participation sweep that Retraction #2 said was "too gentle to have an optimum".

Condition (original generator, C=0.6, sqrt) must reproduce the published
17.16 bps exactly -- that is the regression check that makes every other row
comparable.

Usage: python experiments/14_rerun_under_real_assumptions.py   (~2 min on 2 cores)
"""
from __future__ import annotations

import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

import _common                                       # noqa: E402  (puts the repo on sys.path)
from src.data import make_path                       # noqa: E402
from src.data_calibrated import make_path_calibrated  # noqa: E402
from src.engine import Config, backtest              # noqa: E402
from src.metrics import implementation_shortfall     # noqa: E402

GENERATORS = {"original": make_path, "calibrated": make_path_calibrated}
IMPACTS = {  # label: (C, delta)
    "C=0.6 sqrt (published)": (0.6, 0.5),
    "C=1.0 sqrt": (1.0, 0.5),
    "C=2.28 sqrt (Study B)": (2.28, 0.5),
    "C=2.76 sqrt (Study B upper)": (2.76, 0.5),
    "linear lam=8.27 (Study B)": (8.27, 1.0),
}
VARIANTS = {
    "fixed 5%": dict(mode="fixed", participation=0.05),
    "adaptive k=4": dict(mode="adaptive", participation=0.05, k=4),
    "ramp-only": dict(mode="adaptive", participation=0.05, k=4, ease=False),
    "ease-only": dict(mode="adaptive", participation=0.05, k=4, ramp=False),
    "inverted k=4": dict(mode="inverted", participation=0.05, k=4),
}
SWEEP = (0.03, 0.05, 0.08, 0.12, 0.16, 0.20, 0.25)
N_PATHS, N_SWEEP, SEED0 = 300, 120, 1000            # SEED0 identical to 05_monte_carlo


def one_path(args):
    gen, imp_label, seed, kind = args
    C, delta = IMPACTS[imp_label]
    d = GENERATORS[gen](seed)
    out = []
    items = VARIANTS.items() if kind == "main" else \
        [(f"fixed {p*100:.0f}%", dict(mode="fixed", participation=p)) for p in SWEEP]
    for name, kw in items:
        values, fills = backtest(d, Config(impact_c=C, impact_delta=delta, **kw))
        out.append(dict(generator=gen, impact=imp_label, seed=seed, variant=name,
                        shortfall_bps=implementation_shortfall(fills),
                        pnl_pct=(values.iloc[-1] / values.iloc[0] - 1) * 100))
    return out


def paired(df: pd.DataFrame, metric: str, better_is_lower: bool) -> pd.DataFrame:
    rows = []
    for (g, i), grp in df.groupby(["generator", "impact"], sort=False):
        w = grp.pivot(index="seed", columns="variant", values=metric)
        for v in VARIANTS:
            if v == "fixed 5%":
                continue
            diff = (w[v] - w["fixed 5%"]).dropna()
            n = len(diff); m = diff.mean(); se = diff.std(ddof=1) / np.sqrt(n)
            win = (diff < 0).mean() if better_is_lower else (diff > 0).mean()
            rows.append(dict(generator=g, impact=i, variant=v, metric=metric,
                             diff_vs_fixed5=m, ci_low=m - 1.96 * se, ci_high=m + 1.96 * se,
                             win_rate_pct=100 * win, n=n,
                             significant=abs(m) > 1.96 * se))
    return pd.DataFrame(rows)


def sweep_optimum_ci(s: pd.DataFrame) -> pd.DataFrame:
    """Is the cheapest participation rate REALLY cheaper than the extremes (paired CI)?
    And which rate makes the most money?"""
    rows = []
    for (g, i), grp in s.groupby(["generator", "impact"], sort=False):
        w = grp.pivot(index="seed", columns="variant", values="shortfall_bps")
        best = w.mean().idxmin()
        p = grp.pivot(index="seed", columns="variant", values="pnl_pct")
        pbest = p.mean().idxmax()
        for other in ("fixed 3%", "fixed 25%"):
            if other == best:
                continue
            dd = (w[other] - w[best]).dropna(); se = dd.std(ddof=1) / np.sqrt(len(dd))
            rows.append(dict(generator=g, impact=i, shortfall_best=best, compared_with=other,
                             shortfall_gap_bps=dd.mean(), ci_low=dd.mean() - 1.96 * se,
                             ci_high=dd.mean() + 1.96 * se, pnl_best=pbest))
    return pd.DataFrame(rows)


def main(out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    jobs = [(g, i, SEED0 + s, "main") for g in GENERATORS for i in IMPACTS for s in range(N_PATHS)]
    jobs += [(g, i, SEED0 + s, "sweep") for g in GENERATORS for i in IMPACTS for s in range(N_SWEEP)]
    with Pool() as pool:
        res = pool.map(one_path, jobs, chunksize=20)
    # main jobs carry all 5 variants; sweep jobs carry the 7 fixed rates
    main_df = pd.concat([pd.DataFrame(r) for r, j in zip(res, jobs) if j[3] == "main"])
    sweep_df = pd.concat([pd.DataFrame(r) for r, j in zip(res, jobs) if j[3] == "sweep"])
    main_df.to_csv(out_dir / "14_rerun_raw.csv", index=False)
    sweep_df.to_csv(out_dir / "14_sweep_raw.csv", index=False)

    summ = pd.concat([paired(main_df, "shortfall_bps", True), paired(main_df, "pnl_pct", False)])
    summ.to_csv(out_dir / "14_rerun_paired_summary.csv", index=False)
    sw = sweep_df.groupby(["generator", "impact", "variant"], sort=False).agg(
        shortfall_bps=("shortfall_bps", "mean"), pnl_pct=("pnl_pct", "mean")).reset_index()
    sw["participation"] = sw["variant"].str.extract(r"(\d+)").astype(float)
    sw = sw.sort_values(["generator", "impact", "participation"])
    sw.to_csv(out_dir / "14_sweep_summary.csv", index=False)
    sweep_optimum_ci(sweep_df).to_csv(out_dir / "14_sweep_optimum_ci.csv", index=False)

    # regression check -- the published number, reproduced or not
    reg = summ[(summ.generator == "original") & (summ.impact == "C=0.6 sqrt (published)")
               & (summ.variant == "adaptive k=4") & (summ.metric == "shortfall_bps")].iloc[0]
    print(f"REGRESSION CHECK  adaptive vs fixed, original/C=0.6: {reg.diff_vs_fixed5:.2f} bps "
          f"[{reg.ci_low:.2f}, {reg.ci_high:.2f}]  win {100 - reg.win_rate_pct:.1f}% "
          f"(published 17.16 [15.60, 18.71], 5.3%)")
    pd.set_option("display.width", 220)
    for metric in ("shortfall_bps", "pnl_pct"):
        print(f"\n=== {metric}: variant minus fixed 5% ===")
        t = summ[summ.metric == metric].copy()
        t["cell"] = t.apply(lambda r: f"{r.diff_vs_fixed5:+.2f}{'*' if r.significant else ' '}", axis=1)
        print(t.pivot_table(index=["generator", "impact"], columns="variant", values="cell",
                            aggfunc="first", sort=False).to_string())
    print("\n=== participation sweep (mean shortfall bps / P&L %) ===")
    print(sw.pivot_table(index=["generator", "impact"], columns="participation",
                         values="shortfall_bps", sort=False).round(1).to_string())
    print(sw.pivot_table(index=["generator", "impact"], columns="participation",
                         values="pnl_pct", sort=False).round(2).to_string())


if __name__ == "__main__":
    main(Path(_common.RESULTS))
