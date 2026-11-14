"""Why the "ease" rule looked bad: a single-order laboratory.

Part III tested four explanations for the ease rule's worse fill prices and all four
failed. They all looked for something the PRICE does after a favourable move. This
script shows there is nothing to find there, and where the effect really comes from.

One buy order for Q shares, decided at price 100 (the "arrival price"). The price is
a driftless random walk, so nothing about its future can be predicted. Five speed
rules, the same ones as the engine. Four worlds:

  A  the order always completes, no market impact
  B  the order always completes, with market impact
  C  the order can be cancelled on any day by a coin flip unrelated to price
  D  the order is cancelled when price falls 2% below arrival (what a trend-following
     signal does: it flips after the price drops)

Two ways to score every order:

  fill-price cost  = sum of shares bought x (fill - arrival)          the Parts I-IV metric
  total cost       = fill-price cost + shares NOT bought x (price when the order ended - arrival)

The claim (a theorem, one line): the price change each day has expected value zero and
is unknown when that day's remaining quantity is decided, so the expected TOTAL cost of
every rule is zero before impact. Only the fill-price part can differ between rules, and
only when orders can end early.
"""
import _common
import numpy as np
import pandas as pd

N, T = 200_000, 400                 # paths, max days
P0, STEP = 100.0, 1.2               # arrival price, daily step sd (same scale as make_path)
V, SIGMA = 275_000.0, 0.012         # daily volume, daily volatility used by the impact law
Q, BASE, K = 150_000.0, 0.05, 4.0   # order size (the engine's 15M / 100), base rate, urgency
C_IMPACT = 0.6

RULES = ["fixed", "adaptive", "ease-only", "ramp-only", "inverted"]


def rate(rule, adverse):
    """Same formulas as src/engine.py. `adverse` > 0 means price moved against a buy."""
    if rule == "fixed":
        return np.full_like(adverse, BASE)
    if rule == "inverted":
        u = (1 + K * np.maximum(0, -adverse)) * np.where(adverse > 0.003, 0.5, 1.0)
    else:
        u = np.ones_like(adverse)
        if rule in ("adaptive", "ramp-only"):
            u = u + K * np.maximum(0, adverse)
        if rule in ("adaptive", "ease-only"):
            u = u * np.where(adverse < -0.003, 0.5, 1.0)
    return np.clip(BASE * np.clip(u, 0.4, 3.0), 0.01, 0.25)


def run(world, rule, price, cancel_coin):
    remaining = np.full(N, Q)
    alive = np.ones(N, bool)
    fill_cost = np.zeros(N); impact_cost = np.zeros(N); bought = np.zeros(N)
    end_price = np.full(N, np.nan)
    for t in range(T):
        prev = price[:, t - 1] if t > 0 else np.full(N, P0)
        adverse = (prev - P0) / P0                       # what the rule can see this morning
        if world == "C" and t > 0:
            stop = alive & cancel_coin[:, t]
        elif world == "D" and t > 0:
            stop = alive & (prev <= P0 * 0.98)
        else:
            stop = np.zeros(N, bool)
        end_price[stop] = prev[stop]; alive &= ~stop
        q = np.where(alive, np.minimum(remaining, rate(rule, adverse) * V), 0.0)
        imp = C_IMPACT * SIGMA * np.sqrt(q / V) if world == "B" else 0.0
        fill_cost += q * (price[:, t] * (1 + imp) - P0)
        impact_cost += q * price[:, t] * imp
        bought += q; remaining -= q
        done = alive & (remaining <= 1e-9)
        end_price[done] = price[done, t]; alive &= ~done
        if not alive.any():
            break
    end_price[alive] = price[alive, t]
    total = fill_cost + (Q - bought) * (end_price - P0)
    return fill_cost, total, bought, impact_cost


if __name__ == "__main__":
    rng = np.random.default_rng(17)
    price = P0 + np.cumsum(rng.normal(0.0, STEP, (N, T)), axis=1)      # no drift
    coin = rng.random((N, T)) < 1 / 8
    rows = []
    for world in "ABCD":
        base = None
        for rule in RULES:
            fc, tot, bought, imp = run(world, rule, price, coin)
            if rule == "fixed":
                base = (fc, tot, bought)
            k = 1e4 / (Q * P0)                                         # bps of the intended order
            dfc, dtot = (fc - base[0]) * k, (tot - base[1]) * k
            se = lambda z: 1.96 * z.std(ddof=1) / np.sqrt(len(z))
            rows.append(dict(
                world=world, rule=rule,
                completed_pct=100 * np.mean(bought >= Q - 1e-6),
                fill_price_metric=fc.sum() / (bought.sum() * P0) * 1e4,           # bps per rupee traded
                fill_price_metric_vs_fixed=fc.sum() / (bought.sum() * P0) * 1e4
                                           - base[0].sum() / (base[2].sum() * P0) * 1e4,
                fill_cost_vs_fixed=dfc.mean(), fill_cost_ci=se(dfc),              # bps of intended order
                total_cost=tot.mean() * k, total_cost_vs_fixed=dtot.mean(), total_cost_ci=se(dtot),
                total_cost_sd=tot.std(ddof=1) * k, impact_paid=imp.mean() * k))
    out = pd.DataFrame(rows).round(3)
    out.to_csv(f"{_common.RESULTS}/17_single_order_lab.csv", index=False)
    pd.set_option("display.width", 220)
    print(out.to_string(index=False))
