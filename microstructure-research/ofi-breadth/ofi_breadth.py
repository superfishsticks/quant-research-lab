"""Study A: the published Pass-5 OFI test, applied unchanged to all 9 pairs,
plus one pre-registered regime-conditional extension. See PREREGISTRATION.md.

Usage (from anywhere): python ofi_breadth.py
Reads ../btc_1min_ofi.csv and ../breadth_data/*_1min_ofi.csv (regenerate with ../pull_and_bucket.py).
"""
from __future__ import annotations  # keeps it runnable on Python 3.9

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
           "ADAUSDT", "DOGEUSDT", "AVAXUSDT", "LINKUSDT"]
MAXLAGS = 10
SPLIT = 0.7
FEE_BPS_ROUND_TRIP = (15.0, 20.0)


def load(data_dir: Path, sym: str) -> pd.DataFrame:
    if sym == "BTCUSDT":
        d = pd.read_csv(data_dir.parent / "btc_1min_ofi.csv")      # original file, column 'ofi'
    else:
        d = pd.read_csv(data_dir / f"{sym}_1min_ofi.csv").rename(columns={"ofi_qty": "ofi"})
    d["minute"] = pd.to_datetime(d["minute"])
    d = d.sort_values("minute").reset_index(drop=True)
    # identical construction to unit6/analyze_crypto_26d.py
    d["ret_next"] = (d["close"].shift(-1) - d["close"]) / d["close"]
    d["ret_lag1"] = (d["close"] - d["close"].shift(1)) / d["close"].shift(1)
    # trailing 60-min realised vol, ending at t (known at decision time)
    d["rv60"] = d["ret_lag1"].rolling(60).std()
    return d


def fit(sub: pd.DataFrame, cols: list[str]):
    s = sub.dropna(subset=["ret_next"] + cols)
    X = sm.add_constant(s[cols].values)
    return sm.OLS(s["ret_next"].values, X).fit(cov_type="HAC", cov_kwds={"maxlags": MAXLAGS}), len(s)


def main(data_dir: Path, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    rows1, rows2 = [], []
    for sym in SYMBOLS:
        d = load(data_dir, sym)
        split = int(len(d) * SPLIT)
        ins, oos = d.iloc[:split].copy(), d.iloc[split:].copy()

        # ---- Spec 1: published model -----------------------------------
        r = dict(symbol=sym, n=len(d))
        for tag, sub in [("in", ins), ("oos", oos), ("full", d)]:
            m, n = fit(sub, ["ofi", "ret_lag1"])
            r[f"b_{tag}"], r[f"t_{tag}"], r[f"p_{tag}"] = m.params[1], m.tvalues[1], m.pvalues[1]
        # economic size: predicted move for a top-decile-OFI minute, using the
        # in-sample coefficient and in-sample decile threshold (no peeking)
        thr = ins["ofi"].quantile(0.9)
        top_mean = ins.loc[ins["ofi"] >= thr, "ofi"].mean()
        r["top_decile_ofi"] = top_mean
        r["pred_move_bps"] = r["b_in"] * top_mean * 1e4
        r["ret_std_bps"] = d["ret_lag1"].std() * 1e4
        rows1.append(r)

        # ---- Spec 2: regime-conditional ---------------------------------
        med = ins["rv60"].median()                      # threshold from in-sample only
        for sub in (ins, oos, d):
            sub["hv"] = (sub["rv60"] > med).astype(float)
            sub.loc[sub["rv60"].isna(), "hv"] = np.nan
            sub["ofi_hv"] = sub["ofi"] * sub["hv"]
        d["hv"] = (d["rv60"] > med).astype(float); d.loc[d["rv60"].isna(), "hv"] = np.nan
        d["ofi_hv"] = d["ofi"] * d["hv"]
        r2 = dict(symbol=sym, rv60_median_bps=med * 1e4)
        for tag, sub in [("in", ins), ("oos", oos)]:
            m, n = fit(sub, ["ofi", "ofi_hv", "hv", "ret_lag1"])
            r2[f"d_{tag}"], r2[f"t_{tag}"], r2[f"p_{tag}"] = m.params[2], m.tvalues[2], m.pvalues[2]
            r2[f"b_{tag}"] = m.params[1]
        rows2.append(r2)

    s1, s2 = pd.DataFrame(rows1), pd.DataFrame(rows2)
    for s, coef in [(s1, "b"), (s2, "d")]:
        s["p_oos_holm"] = multipletests(s["p_oos"], method="holm")[1]
        s["same_sign"] = np.sign(s[f"{coef}_in"]) == np.sign(s[f"{coef}_oos"])
        s["survives"] = (s["p_oos_holm"] < 0.05) & s["same_sign"]
    s1.to_csv(out_dir / "spec1_published_model_9pairs.csv", index=False)
    s2.to_csv(out_dir / "spec2_regime_conditional_9pairs.csv", index=False)

    pd.set_option("display.width", 200)
    print("SPEC 1  ret_next = a + b*OFI + c*ret_lag1   (HAC lags 10, 70/30 split)")
    print(s1[["symbol", "b_in", "t_in", "b_oos", "t_oos", "p_oos", "p_oos_holm", "same_sign",
              "survives", "pred_move_bps", "ret_std_bps"]].round(4).to_string(index=False))
    print(f"\nsurvivors: {int(s1['survives'].sum())} / 9   "
          f"(round-trip fee {FEE_BPS_ROUND_TRIP[0]:.0f}-{FEE_BPS_ROUND_TRIP[1]:.0f} bps)")
    print("\nSPEC 2  + OFI x HighVol interaction (d)")
    print(s2[["symbol", "d_in", "t_in", "d_oos", "t_oos", "p_oos", "p_oos_holm", "same_sign",
              "survives"]].round(4).to_string(index=False))
    print(f"\nsurvivors: {int(s2['survives'].sum())} / 9")


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    main(here.parent / "breadth_data", here / "results")
