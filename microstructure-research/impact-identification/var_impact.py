"""Impact identification: from "the market's net flow" towards "one trader's order".

Part IV (../impact-calibration/) regressed each day's price move on that day's net
aggressive buying and read the slope as the execution engine's impact constant. Three
things were wrong or unproven in that reading. This script deals with each.

  1. Reverse causality.  Price moves can cause buying (people chase), which would
     inflate the slope. Test: do past returns predict flow? (the flow equation below)
  2. Temporary vs permanent.  Part of a minute's impact is a bounce that fades. A trader
     working an order all day mostly pays the part that stays. Measure both.
  3. Displacement vs cost.  The slope says how far the PRICE ends up. A trader who buys
     steadily while the price is being pushed pays the AVERAGE of that push, not the
     whole of it: half of it if impact is a straight line, two thirds if it follows the
     square-root law. The engine's constant is a cost, so the slope must be converted.
     (The conversion uses the permanent part only. For an order spread evenly over a
     day the temporary part adds about 1%, computed at the end of main(). An order
     bunched into a few minutes would pay far more of it.)

Method: a two-equation model on 1-minute data (a vector autoregression, after
Hasbrouck 1991), fitted per coin:

    return_t = sum_k a_k return_{t-k} + sum_{k>=0} b_k flow_{t-k} + noise     (k up to 20 min)
    flow_t   = sum_k c_k return_{t-k} + sum_k d_k flow_{t-k}      + noise

Units: return in units of that day's volatility, flow as a fraction of that day's
volume, so a coefficient reads "volatilities of price move per day's-volume of buying".
The identifying assumption is the standard one: within a minute, buying moves the price
and not the other way round. It cannot be tested with 1-minute bars.

"Permanent impact" = the total price response, 4 hours later, to one unit of buying
that triggers no further buying by others. The main run looks back 20 minutes; a second
run looks back 60, because a 20-minute model cannot show fading that takes longer. That is the right notion for a trader's own
order if the persistence in market-wide flow comes from other traders splitting THEIR
orders, which is the usual reading (and an assumption).

Reads ../btc_1min_ofi.csv and ../breadth_data/*_1min_ofi.csv.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
           "ADAUSDT", "DOGEUSDT", "AVAXUSDT", "LINKUSDT"]
L, H, N_BOOT = 20, 240, 200
RNG = np.random.default_rng(11)


def load(data_dir: Path, sym: str) -> pd.DataFrame:
    if sym == "BTCUSDT":
        d = pd.read_csv(data_dir.parent / "btc_1min_ofi.csv", parse_dates=["minute"]).rename(
            columns={"buy_vol": "buy_qty", "sell_vol": "sell_qty", "total_vol": "total_qty"})
    else:
        d = pd.read_csv(data_dir / f"{sym}_1min_ofi.csv", parse_dates=["minute"])
    d = d.sort_values("minute").reset_index(drop=True)
    d["day"] = d["minute"].dt.floor("D")
    d["lr"] = np.log(d["close"]).diff()
    sig = d.groupby("day")["lr"].transform(lambda z: np.sqrt(np.nansum(z ** 2)))
    vol = d.groupby("day")["total_qty"].transform("sum")
    d["y"] = d["lr"] / sig
    d["x"] = (d["buy_qty"] - d["sell_qty"]) / vol
    return d.dropna(subset=["y", "x"]).reset_index(drop=True)


def design(y, x):
    """Lagged regressors for both equations. Row t holds the true lags of minute t."""
    n = len(y)
    lag = lambda v, ks: np.column_stack([np.roll(v, k) for k in ks])
    Xr = np.column_stack([np.ones(n), lag(y, range(1, L + 1)), lag(x, range(0, L + 1))])[L:]
    Xf = np.column_stack([np.ones(n), lag(y, range(1, L + 1)), lag(x, range(1, L + 1))])[L:]
    return Xr, Xf, y[L:], x[L:]


def solve(Xr, Xf, yy, xx):
    br = np.linalg.lstsq(Xr, yy, rcond=None)[0]
    bf = np.linalg.lstsq(Xf, xx, rcond=None)[0]
    return br[1:L + 1], br[L + 1:], bf[1:L + 1], bf[L + 1:]        # a, b, c, d


def response(a, b, c, d, induced: bool):
    """Cumulative price and flow response to one unit of buying at minute 0."""
    ys, xs = np.zeros(H + 1), np.zeros(H + 1)
    xs[0], ys[0] = 1.0, b[0]
    for t in range(1, H + 1):
        m = min(L, t)
        if induced:
            xs[t] = c[:m] @ ys[t - 1::-1][:m] + d[:m] @ xs[t - 1::-1][:m]
        ys[t] = a[:m] @ ys[t - 1::-1][:m] + b[:m + 1] @ xs[t::-1][:m + 1]
    return ys.cumsum(), xs.cumsum()


def analyse(d: pd.DataFrame) -> dict:
    y, x = d["y"].values, d["x"].values
    Xr, Xf, yy, xx = design(y, x)
    a, b, c, dd = solve(Xr, Xf, yy, xx)
    g_direct, _ = response(a, b, c, dd, induced=False)
    g_full, f_full = response(a, b, c, dd, induced=True)
    # reverse causality: how much of flow do past returns explain, beyond past flow?
    res_u = xx - Xf @ np.linalg.lstsq(Xf, xx, rcond=None)[0]
    X0 = np.delete(Xf, np.arange(1, L + 1), axis=1)
    res_r = xx - X0 @ np.linalg.lstsq(X0, xx, rcond=None)[0]
    daily = d.groupby("day").agg(x=("x", "sum"), y=("y", "sum"))
    lr_day = d.groupby("day")["lr"].sum()
    rv_day = d.groupby("day")["lr"].apply(lambda z: np.sqrt(np.nansum(z ** 2)))
    return dict(
        same_minute=b[0], after_20min=g_direct[20], permanent=g_direct[-1],
        fades_pct=100 * (1 - g_direct[-1] / b[0]),
        with_follow_on_flow=g_full[-1], flow_multiplier=f_full[-1],
        naive_1min_slope=(x @ y) / (x @ x), naive_daily_slope=(daily.x @ daily.y) / (daily.x @ daily.x),
        returns_explain_flow_pct=100 * (res_r @ res_r - res_u @ res_u) / (res_r @ res_r),
        rv_over_close_to_close=float(rv_day.mean() / lr_day.std(ddof=1)),
        _curve=g_direct, _design=(Xr, Xf, yy, xx), _days=d["day"].values[L:])


def self_test(reps: int = 20) -> dict:
    """Plant a known answer: permanent impact 10, a same-minute bounce of +8 that fades
    over three minutes, persistent flow and price-chasing feedback, with the same amount
    of data and noise as one real coin. Repeat 20 times. The estimator passes if it
    returns ~10 and ~18 on average; the spread shows how precise ONE coin's estimate is."""
    n, perm, same = 37_000, [], []
    for _ in range(reps):
        eta, eps = RNG.normal(0, 5e-4, n), RNG.normal(0, 0.026, n)
        x, r = np.zeros(n), np.zeros(n)
        for t in range(3, n):
            x[t] = 0.3 * x[t - 1] + 0.002 * r[t - 1] + eta[t]
            r[t] = 18 * x[t] - 4 * x[t - 1] - 3 * x[t - 2] - 1 * x[t - 3] + eps[t]
        a, b, c, d = solve(*design(r, x))
        perm.append(response(a, b, c, d, induced=False)[0][-1]); same.append(b[0])
    return dict(planted_same_minute=18.0, recovered_same_minute=float(np.mean(same)),
                planted_permanent=10.0, recovered_permanent=float(np.mean(perm)),
                one_coin_sd_of_permanent=float(np.std(perm, ddof=1)))


def main():
    here = Path(__file__).resolve().parent
    data_dir, out_dir = here.parent / "breadth_data", here / "results"
    out_dir.mkdir(exist_ok=True)

    st = self_test()
    print("self-test (planted answer):", {k: round(v, 2) for k, v in st.items()})
    tol = 3 * st["one_coin_sd_of_permanent"] / np.sqrt(20)          # 3 standard errors of the mean
    assert abs(st["recovered_permanent"] - 10) < tol and abs(st["recovered_same_minute"] - 18) < 0.5

    res = {s: analyse(load(data_dir, s)) for s in SYMBOLS}
    table = pd.DataFrame([{"symbol": s, **{k: v for k, v in r.items() if not k.startswith("_")}}
                          for s, r in res.items()])
    table.to_csv(out_dir / "var_impact_by_coin.csv", index=False)
    pd.DataFrame({"minutes_after": np.arange(H + 1),
                  **{s: res[s]["_curve"] for s in SYMBOLS}}).to_csv(out_dir / "var_response_curves.csv", index=False)

    # day-block bootstrap of the cross-coin MEDIAN permanent impact (same days for every coin)
    days = np.unique(np.concatenate([res[s]["_days"] for s in SYMBOLS]))
    idx = {s: {dd: np.where(res[s]["_days"] == dd)[0] for dd in days} for s in SYMBOLS}
    meds = []
    for _ in range(N_BOOT):
        pick = RNG.choice(days, len(days))
        vals = []
        for s in SYMBOLS:
            rows = np.concatenate([idx[s][dd] for dd in pick])
            Xr, Xf, yy, xx = res[s]["_design"]
            a, b, c, d = solve(Xr[rows], Xf[rows], yy[rows], xx[rows])
            vals.append(response(a, b, c, d, induced=False)[0][-1])
        meds.append(np.median(vals))
    lam = float(table["permanent"].median()); lo, hi = np.quantile(meds, [0.025, 0.975])

    # robustness: let the model look back 60 minutes instead of 20. With 20 lags the
    # response is forced to settle by minute 20; with 60 it is free to keep fading.
    global L
    L = 60
    long = []
    for s in SYMBOLS:
        d = load(data_dir, s)
        a, b, c, dd = solve(*design(d["y"].values, d["x"].values))
        long.append((b[0], response(a, b, c, dd, induced=False)[0][-1]))
    L = 20
    long = np.array(long)
    lam60 = float(np.median(long[:, 1])); fades60 = float(np.median(100 * (1 - long[:, 1] / long[:, 0])))

    # ---- from price displacement to a trader's cost -------------------------------------
    # Buying a fraction phi of the day's volume, evenly through the day.
    # straight-line impact : price ends lam*phi higher; average price paid is half that.
    # square-root impact   : price ends Y*sqrt(phi) higher; average paid is two thirds of that.
    rows = []
    for label, kind, coef in [("engine as published (literature value)", "sqrt_cost", 0.6),
                              ("Part IV reading (displacement used as cost)", "sqrt_cost", 2.28),
                              ("Part IV, converted to a cost (x 2/3)", "sqrt_cost", 2.28 * 2 / 3),
                              ("daily net-flow slope 8.27, as a cost (x 1/2)", "lin_cost", 8.27 / 2),
                              (f"VAR permanent impact {lam:.1f}, as a cost (x 1/2)", "lin_cost", lam / 2),
                              (f"same with 60 lags: {lam60:.1f}, as a cost (x 1/2)", "lin_cost", lam60 / 2)]:
        r = dict(model=label, engine_delta=0.5 if kind == "sqrt_cost" else 1.0, engine_coef=coef)
        for phi in (0.05, 0.10, 0.25):
            cost = coef * np.sqrt(phi) if kind == "sqrt_cost" else coef * phi
            r[f"cost_at_{int(phi * 100)}pct_in_vol_units"] = cost
            r[f"sqrt_equiv_C_at_{int(phi * 100)}pct"] = cost / np.sqrt(phi)
        rows.append(r)
    conv = pd.DataFrame(rows)
    conv.to_csv(out_dir / "cost_conversion.csv", index=False)

    # The x 1/2 conversion uses only the permanent part. How much does the temporary part
    # add for an order spread evenly over a day (1,440 one-minute slices)? Each slice also
    # pays the not-yet-faded part of the slices just before it: sum over lags of
    # (response - permanent), per slice, against permanent x phi / 2 for the whole order.
    extra = []
    for s in SYMBOLS:
        g = res[s]["_curve"]
        extra.append(100 * 2 * (g - g[-1]).sum() / (1440 * g[-1]))
    temp_adds_median, temp_adds_max = float(np.median(extra)), float(np.max(extra))
    summary = pd.DataFrame([dict(
        median_same_minute=table["same_minute"].median(), median_permanent=lam,
        median_permanent_60lags=lam60, median_fades_pct_60lags=fades60,
        temporary_part_adds_pct_median=temp_adds_median, temporary_part_adds_pct_max=temp_adds_max,
        permanent_ci_low=lo, permanent_ci_high=hi, median_fades_pct=table["fades_pct"].median(),
        median_naive_daily_slope=table["naive_daily_slope"].median(),
        max_returns_explain_flow_pct=table["returns_explain_flow_pct"].max(),
        median_rv_over_close_to_close=table["rv_over_close_to_close"].median(), **st)])
    summary.to_csv(out_dir / "var_summary.csv", index=False)

    pd.set_option("display.width", 230)
    print(table.round(2).to_string(index=False))
    print(f"\nmedian permanent impact {lam:.2f}  (95% CI {lo:.2f} to {hi:.2f}, day-block bootstrap of the median)")
    print(f"with 60 lags instead of 20: permanent {lam60:.2f}, {fades60:.0f}% of the same-minute push fades")
    print(f"temporary part adds {temp_adds_median:.1f}% (median coin; max {temp_adds_max:.1f}%) to an evenly spread day-long order")
    print(conv.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
