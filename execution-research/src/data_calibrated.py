"""Study C: a synthetic generator with REAL volatility and volume behaviour.

Why: the flagship result (adaptive loses 17.2 bps) ran on `make_path`, where
volume is drawn iid and volatility is constant. The repo's own real-data check
(real-data/README.md) measured what real daily data has instead. The
"calibrated generator" that docs/FINDINGS_PART_III.md refers to was never committed
(absent from all git history), so this rebuilds one, in the open, with its targets written down first.

Targets (real AAPL, 146 daily returns, from the closes/volumes embedded in
real-data/liquidity_test.py, recomputed in this study):
    return ACF(1)            ~0.00   (direction unpredictable)
    |return| ACF(1)          0.03    (repo range across AAPL/KO/SPY: 0.03-0.14)
    log-volume ACF(1)        0.44    (repo range: 0.37-0.64)
    corr(log volume, |ret|)  0.56    (repo range: 0.48-0.57)
    sd(log volume)           0.33

Model:
    returns   r_t = mu + s_t * z_t,      s_t^2 = w + a * (r_{t-1}-mu)^2 + b * s_{t-1}^2   (GARCH(1,1))
    volume    lv_t = m + phi * (lv_{t-1} - m) + g * (|z_t| * s_t / s_bar - E|z|) + e_t
The g-term is what couples volume to the size of today's move; phi gives persistence.
Scale is kept identical to make_path (daily vol ~1.2%, mean volume ~275k) so the
SAME order sizes face the SAME average liquidity. Only the dynamics change.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

S_BAR = 0.012          # unconditional daily vol (make_path: 1.2 on a ~100 price)
MU = 0.0003            # make_path drift 0.03 on ~100
GARCH_A, GARCH_B = 0.08, 0.85
MEAN_VOLUME = 275_000.0
# fitted below by fit_volume_params(); frozen here so every run uses the same numbers
PHI, GAMMA, ETA_SD = 0.40, 0.30, 0.24


def make_path_calibrated(seed, n=300, phi=PHI, gamma=GAMMA, eta_sd=ETA_SD,
                         short=5, long=20, start=100.0):
    rng = np.random.default_rng(seed)
    w = S_BAR ** 2 * (1 - GARCH_A - GARCH_B)
    s2, prev_eps = S_BAR ** 2, 0.0
    z = rng.standard_normal(n)
    e = rng.normal(0.0, eta_sd, n)
    r = np.empty(n); s = np.empty(n)
    for t in range(n):
        s2 = w + GARCH_A * prev_eps ** 2 + GARCH_B * s2
        s[t] = np.sqrt(s2)
        prev_eps = s[t] * z[t]
        r[t] = MU + prev_eps
    shock = np.abs(z) * s / S_BAR - np.sqrt(2 / np.pi)
    lv = np.empty(n); m = 0.0; prev = 0.0
    for t in range(n):
        prev = phi * prev + gamma * shock[t] + e[t]
        lv[t] = prev
    lv = lv - lv.mean()                                   # level fixed below
    volume = MEAN_VOLUME * np.exp(lv) / np.exp(lv).mean()
    close = start * np.exp(np.cumsum(r))

    d = pd.DataFrame({"close": close, "volume": volume},
                     index=pd.bdate_range("2025-06-02", periods=n))
    d["short_ma"] = d["close"].rolling(short).mean()
    d["long_ma"] = d["close"].rolling(long).mean()
    d["signal"] = (d["short_ma"] > d["long_ma"]).astype(float)
    d.loc[d["long_ma"].isna(), "signal"] = 0.0
    d["prev_close"] = d["close"].shift(1)
    d["vol_forecast"] = d["volume"].shift(1).rolling(20).mean()   # unchanged definition
    d["vol_20d"] = d["close"].pct_change().rolling(20).std()
    return d


def acf(x, k=1):
    x = np.asarray(x, float); x = x - x.mean()
    return float((x[k:] * x[:-k]).sum() / (x ** 2).sum())


def path_stats(d):
    r = np.diff(np.log(d["close"].values)); lv = np.log(d["volume"].values[1:])
    f = d["vol_forecast"].dropna(); a = d["volume"].loc[f.index]
    return dict(ret_acf=acf(r), absret_acf=acf(np.abs(r)), logv_acf=acf(lv),
                corr_logv_absret=float(np.corrcoef(lv, np.abs(r))[0, 1]),
                sd_logv=float(lv.std()), sd_ret=float(r.std()),
                fcst_corr=float(np.corrcoef(f, a)[0, 1]))


def summarize(maker, seeds, **kw):
    return pd.DataFrame([path_stats(maker(s, **kw)) for s in seeds]).median()


def fit_volume_params(seeds=range(200)):
    """Small grid search: pick (phi, gamma, eta_sd) whose MEDIAN path statistics
    sit closest to the AAPL targets."""
    tgt = dict(logv_acf=0.44, corr_logv_absret=0.56, sd_logv=0.33)
    best = None
    for phi in (0.2, 0.3, 0.4, 0.5):
        for gamma in (0.4, 0.6, 0.8, 1.0):
            for eta in (0.12, 0.17, 0.22, 0.27):
                m = summarize(make_path_calibrated, seeds, phi=phi, gamma=gamma, eta_sd=eta)
                loss = sum((m[k] - v) ** 2 / v ** 2 for k, v in tgt.items())
                if best is None or loss < best[0]:
                    best = (loss, phi, gamma, eta, m)
    return best
