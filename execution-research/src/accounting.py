"""Complete cost accounting (Part V).

The metric used in Parts I-IV, `implementation_shortfall`, looks only at the shares
that were actually traded: (average fill price - decision price), per rupee traded.
It has no term for the shares that were NOT traded. When an order can be cut short
(here: whenever the signal flips before the order is finished), that missing term is
not small, and it is not the same for every execution rule.

The complete version is Perold's implementation shortfall: compare the real portfolio
with a PAPER portfolio that gets the strategy's target position instantly, at the
decision price, for free.

    total shortfall = paper portfolio's final value - real portfolio's final value

and it splits exactly, day by day, into three parts:

    delay   = (paper shares - real shares) x (next day's price change)
              what being off-target cost (or earned) while the order was still working
    impact  = shares traded x price x impact       the price you moved against yourself
    fees    = rupees traded x fee rate

Because the paper portfolio is the same for every execution rule on a given price
path, the DIFFERENCE in total shortfall between two rules is exactly minus the
difference in their P&L. So "which rule costs less in total" and "which rule makes
more money" are the same question.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .engine import Config, backtest
from .metrics import implementation_shortfall


def complete_accounting(d, cfg: Config | None = None, signal_col: str = "signal") -> dict:
    """Run one configuration on one path and return every cost component.

    All rupee amounts are returned in basis points OF STARTING CAPITAL, so they add up.
    `exec_bps_traded` is the old executed-fills metric (bps of rupees traded), included
    for comparison; it does not add to the others.
    """
    cfg = cfg or Config()
    trace: list = []
    values, fills = backtest(d, cfg, signal_col, trace=trace)
    t = pd.DataFrame(trace)
    if t.empty:
        return {}

    close, sig, shares = t["close"].values, t["sig"].values, t["shares"].values
    paper_value = cfg.capital
    delay = 0.0
    paper_shares = np.zeros(len(t))
    for i in range(len(t)):
        if i > 0:
            dclose = close[i] - close[i - 1]
            paper_value += paper_shares[i - 1] * dclose
            delay += (paper_shares[i - 1] - shares[i - 1]) * dclose
        # the paper portfolio trades instantly, at today's close, at no cost
        paper_shares[i] = paper_value / close[i] if sig[i] == 1 else 0.0

    real_value = float(values.iloc[-1])
    impact, fees = float(t["impact_rs"].sum()), float(t["fee_rs"].sum())
    total = paper_value - real_value
    k = 1e4 / cfg.capital
    traded = float(sum(f.qty * f.close for f in fills))
    # the old metric's numerator, in rupees: executed shares x (fill - decision price)
    executed = float(sum(f.direction * (f.price - f.ref) * f.qty for f in fills))
    return dict(
        total_bps=total * k,
        # split 1: what happened while off-target / what trading itself cost
        delay_bps=delay * k, impact_bps=impact * k, fees_bps=fees * k,
        identity_gap_bps=(total - delay - impact - fees) * k,       # should be ~0
        # split 2 (Perold): the traded shares, the untraded shares, the fees
        executed_bps=executed * k,
        opportunity_bps=(total - executed - fees) * k,
        pnl_pct=(real_value / cfg.capital - 1) * 100,
        paper_pnl_pct=(paper_value / cfg.capital - 1) * 100,
        turnover=traded / cfg.capital,                              # rupees traded / capital
        exec_bps_traded=implementation_shortfall(fills),            # the Parts I-IV metric
        exposure=float(np.mean(shares * close) / cfg.capital),      # average rupees invested / capital
        paper_exposure=float(np.mean(paper_shares * close) / cfg.capital),
        n_fills=len(fills),
    )


def paired(df: pd.DataFrame, col: str, base: str, by: str = "variant", key: str = "seed") -> pd.DataFrame:
    """Paired difference of `col` for every variant against `base`, across paths."""
    w = df.pivot(index=key, columns=by, values=col)
    rows = []
    for v in w.columns:
        if v == base:
            continue
        diff = (w[v] - w[base]).dropna()
        n = len(diff); m = diff.mean(); se = diff.std(ddof=1) / np.sqrt(n)
        rows.append(dict(variant=v, metric=col, mean_diff=m, ci_low=m - 1.96 * se,
                         ci_high=m + 1.96 * se, pct_paths_positive=100 * (diff > 0).mean(), n=n))
    return pd.DataFrame(rows)
