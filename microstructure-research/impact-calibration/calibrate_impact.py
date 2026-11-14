"""Study B: calibrate the execution engine's impact constant C on real trades.

The engine (execution-research/src/engine.py) charges, for q shares bought on a
day with total volume V and daily volatility sigma:

    impact (as a fraction of price) = C * sigma * sqrt(q / V)        C = 0.6 (literature)

We cannot see any single trader's orders, only the market's NET aggressive flow.
So we treat each window's net flow Q = buys - sells as if it were one order, and ask:
how far did price move, in units of that day's sigma, per unit of sqrt(Q / V)?

    y = r_T / sigma_day      x = Q_T / V_day      fit  y = C * sign(x) * |x|^delta

delta = 0.5 is the engine's square-root assumption; delta = 1 is a straight line.
Fitting delta freely tests the SHAPE, not just the constant.

Usage (from anywhere): python calibrate_impact.py
Reads ../btc_1min_ofi.csv and ../breadth_data/*_1min_ofi.csv (regenerate with ../pull_and_bucket.py).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
           "ADAUSDT", "DOGEUSDT", "AVAXUSDT", "LINKUSDT"]
WINDOWS = [1, 5, 15, 60, 240, 1440]          # minutes
N_BOOT = 1000
RNG = np.random.default_rng(7)


def power_law(x, C, delta):
    return C * np.sign(x) * np.abs(x) ** delta


def load(data_dir: Path, sym: str) -> pd.DataFrame:
    if sym == "BTCUSDT":
        d = pd.read_csv(data_dir.parent / "btc_1min_ofi.csv", parse_dates=["minute"]).rename(
            columns={"buy_vol": "buy_qty", "sell_vol": "sell_qty", "total_vol": "total_qty"})
    else:
        d = pd.read_csv(data_dir / f"{sym}_1min_ofi.csv", parse_dates=["minute"])
    d = d.sort_values("minute").reset_index(drop=True)
    d["day"] = d["minute"].dt.floor("D")
    d["lr"] = np.log(d["close"]).diff()
    return d[["minute", "day", "buy_qty", "sell_qty", "total_qty", "close", "lr"]]


def windows_for(d: pd.DataFrame, sym: str, T: int) -> pd.DataFrame:
    """Non-overlapping T-minute blocks, aligned to midnight. Normalised by THAT
    day's realised vol and total volume (the engine's sigma and V)."""
    day_sigma = d.groupby("day")["lr"].apply(lambda z: np.sqrt(np.nansum(z ** 2)))
    day_vol = d.groupby("day")["total_qty"].sum()
    mins = (d["minute"] - d["day"]).dt.total_seconds() // 60
    d = d.assign(block=d["day"] + pd.to_timedelta((mins // T) * T, unit="min"))
    g = d.groupby("block").agg(day=("day", "first"), B=("buy_qty", "sum"),
                               S=("sell_qty", "sum"), r=("lr", "sum"), n=("lr", "size"))
    g = g[g["n"] >= 0.9 * T].dropna()             # drop thin blocks
    g["sigma"] = g["day"].map(day_sigma)
    g["V"] = g["day"].map(day_vol)
    g["x"] = (g["B"] - g["S"]) / g["V"]
    g["y"] = g["r"] / g["sigma"]
    g["symbol"], g["T"] = sym, T
    return g.reset_index()[["symbol", "T", "day", "x", "y"]]


def fit_all(w: pd.DataFrame) -> dict:
    x, y = w["x"].values, w["y"].values
    (C, delta), _ = curve_fit(power_law, x, y, p0=(0.6, 0.5), maxfev=20000)
    g05 = np.sign(x) * np.sqrt(np.abs(x))
    C05 = float((g05 @ y) / (g05 @ g05))           # least squares, delta fixed at 0.5
    lam = float((x @ y) / (x @ x))                 # delta fixed at 1 (linear)
    tss = float(((y - y.mean()) ** 2).sum())
    r2 = lambda pred: 1 - float(((y - pred) ** 2).sum()) / tss
    return dict(C_free=C, delta=delta, C_sqrt=C05, lam_linear=lam,
                r2_free=r2(power_law(x, C, delta)), r2_sqrt=r2(C05 * g05), r2_linear=r2(lam * x))


def bootstrap(w: pd.DataFrame) -> dict:
    """Resample whole asset-days (keeps within-day dependence intact)."""
    keys = w[["symbol", "day"]].drop_duplicates().values
    grouped = {(s, dd): grp for (s, dd), grp in w.groupby(["symbol", "day"])}
    out = []
    for _ in range(N_BOOT):
        pick = keys[RNG.integers(0, len(keys), len(keys))]
        b = pd.concat([grouped[(s, dd)] for s, dd in pick])
        try:
            out.append(fit_all(b))
        except RuntimeError:
            continue
    o = pd.DataFrame(out)
    return {f"{k}_lo": o[k].quantile(0.025) for k in ("C_free", "delta", "C_sqrt")} | \
           {f"{k}_hi": o[k].quantile(0.975) for k in ("C_free", "delta", "C_sqrt")}


def self_test(w: pd.DataFrame, C_true=0.6, d_true=0.5, reps=200) -> dict:
    """Plant a known law in data shaped like ours (same x values, same noise
    level), refit, repeat. The fitter passes only if the planted values come
    back. Reports the median and the 5-95% range of what comes back."""
    x = w["x"].values
    noise_sd = np.std(w["y"].values)
    got = []
    for _ in range(reps):
        y = power_law(x, C_true, d_true) + RNG.normal(0, noise_sd, len(x))
        try:
            got.append(fit_all(pd.DataFrame({"x": x, "y": y})))
        except RuntimeError:
            continue
    g = pd.DataFrame(got)
    q = lambda k, p: float(g[k].quantile(p))
    return {f"st_{k}_{tag}": q(k, p) for k in ("C_free", "delta", "C_sqrt")
            for tag, p in (("p05", 0.05), ("med", 0.5), ("p95", 0.95))}


def main(data_dir: Path, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    frames = {sym: load(data_dir, sym) for sym in SYMBOLS}
    all_w = pd.concat([windows_for(frames[s], s, T) for s in SYMBOLS for T in WINDOWS])
    all_w.to_csv(out_dir / "impact_windows.csv", index=False)

    # imbalance sanity: is there a structural offset in x per asset?
    off = all_w[all_w["T"] == 1440].groupby("symbol")["x"].agg(["mean", "std", "count"])
    print("daily net-flow imbalance x per asset (mean should be ~0):\n", off.round(4), "\n")

    rows = []
    for T in WINDOWS:
        w = all_w[all_w["T"] == T]
        r = dict(T_min=T, n=len(w), x_abs_median=w["x"].abs().median(),
                 x_abs_p99=w["x"].abs().quantile(0.99)) | fit_all(w)
        r |= self_test(w, reps=200 if T >= 60 else 40)
        if T in (60, 1440):                       # bootstrap the two that matter
            r |= bootstrap(w)
        rows.append(r)
        print(f"T={T:5d}  done")
    res = pd.DataFrame(rows)
    res.to_csv(out_dir / "impact_fit_by_window.csv", index=False)

    per = []
    for s in SYMBOLS:
        w = all_w[(all_w["T"] == 1440) & (all_w["symbol"] == s)]
        f = fit_all(w)
        per.append(dict(symbol=s, n_days=len(w), C_sqrt=f["C_sqrt"], r2_sqrt=f["r2_sqrt"]))
    per = pd.DataFrame(per)
    per.to_csv(out_dir / "impact_daily_per_asset.csv", index=False)

    pd.set_option("display.width", 220)
    print(res.round(3).to_string(index=False))
    print("\nper-asset daily C (delta fixed 0.5):\n", per.round(3).to_string(index=False))


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    main(here.parent / "breadth_data", here / "results")
