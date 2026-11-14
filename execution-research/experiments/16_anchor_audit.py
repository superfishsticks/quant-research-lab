"""Bugs #5 and #6: where the order's "decision price" came from.

The fill-price metric of Parts I-IV compares each fill with the order's reference
price `ref`. This script checks, on the same 300 paths as the flagship result, whether
`ref` was the price at which the decision was actually made.

  Bug #5  The signal is computed from TODAY's close, but ref was YESTERDAY's close.
          The move that created the signal was therefore booked as execution cost.
  Bug #6  ref was cleared only when the position reached its target. If the signal
          flipped first, the opposite order inherited the old order's ref.

The fixed-rate rule ignores ref when it trades, so its fills are identical whatever the
benchmark. That lets us re-score the SAME fills against three benchmarks and split the
published number cleanly.
"""
import _common
import numpy as np
import pandas as pd
from src import Config, backtest, make_path
from src.engine import fills_to_frame

N_PATHS, SEED0 = 300, 1000


def audit(seed):
    d = make_path(seed).reset_index(drop=True)
    _, fills = backtest(d, Config())                       # legacy anchor, fixed 5%
    f = fills_to_frame(fills)
    _, fills_a = backtest(d, Config(anchor="arrival"))
    fa = fills_to_frame(fills_a)
    assert np.allclose(f["qty"], fa["qty"]) and np.allclose(f["price"], fa["price"])  # same fills

    # the day each fill's decision was made = last signal change at or before the fill
    change = d["signal"].ne(d["signal"].shift(1)) & d["vol_forecast"].notna()
    first_valid = d["vol_forecast"].first_valid_index()
    change.loc[first_valid] = True
    decision_day = pd.Series(np.where(change, d.index, np.nan)).ffill()
    f["decision_day"] = decision_day.loc[f["day"]].astype(int).values
    f["ref_prev_close"] = d["prev_close"].loc[f["decision_day"]].values   # fixes #6 only
    f["ref_arrival"] = d["close"].loc[f["decision_day"]].values           # fixes #5 and #6
    assert np.allclose(f["ref_arrival"], fa["ref"])                       # engine agrees

    # Bug #6: a fill is "inherited" if its legacy ref is not its own order's prev_close
    f["inherited"] = ~np.isclose(f["ref"], f["ref_prev_close"])
    f["notional"] = f["qty"] * f["close"]
    out = dict(seed=seed, notional=f["notional"].sum(),
               inherited_notional=f.loc[f["inherited"], "notional"].sum(),
               impact_rs=(f["direction"] * (f["price"] - f["close"]) * f["qty"]).sum())
    for name, col in [("legacy", "ref"), ("prev_close", "ref_prev_close"), ("arrival", "ref_arrival")]:
        out[f"cost_{name}"] = (f["direction"] * (f["price"] - f[col]) * f["qty"]).sum()
        out[f"den_{name}"] = (f["qty"] * f[col]).sum()
    # Bug #5: how far did price move, in the order's direction, on the decision day itself?
    dd = f.drop_duplicates("decision_day")
    jump = dd["direction"].values * (d["close"].loc[dd["decision_day"]].values /
                                     d["prev_close"].loc[dd["decision_day"]].values - 1) * 1e4
    out["jump_bps_mean"], out["n_orders"] = float(np.mean(jump)), len(dd)
    out["jump_positive_share"] = float(np.mean(jump > 0))

    # How many orders were cut short? An order "finished" if, on the last day before the
    # next signal change, the position had reached its target (within 1%).
    trace = []
    backtest(d, Config(anchor="arrival"), trace=trace)
    t = pd.DataFrame(trace).set_index("day")
    days = sorted(dd["decision_day"].tolist())
    finished = []
    for a, b in zip(days[:-1], days[1:]):                 # the last order runs into the end of the path
        last = t.loc[b - 1]
        invested = last["shares"] * last["close"] / (last["cash"] + last["shares"] * last["close"])
        finished.append(invested > 0.99 if last["sig"] == 1 else last["shares"] < 1e-6)
    out["orders_checked"], out["orders_finished"] = len(finished), int(np.sum(finished))
    return out


if __name__ == "__main__":
    r = pd.DataFrame([audit(SEED0 + i) for i in range(N_PATHS)])
    r.to_csv(f"{_common.RESULTS}/16_anchor_audit_raw.csv", index=False)
    lvl = {k: (r[f"cost_{k}"] / r[f"den_{k}"] * 1e4) for k in ("legacy", "prev_close", "arrival")}
    impact = r["impact_rs"] / r["den_arrival"] * 1e4
    rows = [
        ("published metric (legacy anchor)", lvl["legacy"].mean()),
        ("after fixing Bug #6 only (new order at every signal flip)", lvl["prev_close"].mean()),
        ("after fixing Bug #5 as well (decision price = signal-day close)", lvl["arrival"].mean()),
        ("   of which: market impact actually paid", impact.mean()),
        ("   of which: price drift between decision and fills", (lvl["arrival"] - impact).mean()),
    ]
    s = pd.DataFrame(rows, columns=["fixed 5%, fill-price metric", "bps per rupee traded"]).round(2)
    s.to_csv(f"{_common.RESULTS}/16_anchor_audit_summary.csv", index=False)
    facts = pd.DataFrame([
        ("share of traded rupees scored against an inherited (stale) ref, %", 100 * r["inherited_notional"].sum() / r["notional"].sum()),
        ("average move on the decision day, in the order's direction, bps", r["jump_bps_mean"].mean()),
        ("share of orders whose decision-day move was in the order's direction, %", 100 * np.average(r["jump_positive_share"], weights=r["n_orders"])),
        ("orders per path (signal changes that traded)", r["n_orders"].mean()),
        ("share of orders cut short by the next signal change, %",
         100 * (1 - r["orders_finished"].sum() / r["orders_checked"].sum())),
    ], columns=["fact", "value"]).round(2)
    facts.to_csv(f"{_common.RESULTS}/16_anchor_audit_facts.csv", index=False)
    pd.set_option("display.width", 200); pd.set_option("display.max_colwidth", 90)
    print(s.to_string(index=False)); print(); print(facts.to_string(index=False))
    print(f"\nregression: legacy level {lvl['legacy'].mean():.2f} bps (published 180.89)")
