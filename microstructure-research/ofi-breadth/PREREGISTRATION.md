# Study A — pre-registration (written before any of these numbers were computed)

Written 2026-11-14, before running `ofi_breadth.py`. The point of writing this first:
with 9 assets and 2 specifications there are 18 chances to "find something". Deciding
the test, the threshold and the correction in advance is what stops a lucky number
from being reported as a discovery (the BNB lesson from the RL breadth test).

## Data
The 9 one-minute files already used in the RL breadth test (Aug 31 – Sep 25 2026,
Binance spot, true aggressor side from `is_buyer_maker`). BTC uses the original file
(`ofi` column); the other 8 use `ofi_qty` (same formula: (buy_qty − sell_qty) / total_qty).

## Spec 1 — the published Pass-5 model, unchanged, applied to every pair
    ret_next = a + b·OFI + c·ret_lag1         (OLS, HAC/Newey-West SEs, maxlags = 10)
Split: first 70% of minutes = in-sample, last 30% = out-of-sample (same as Pass 5).
Check that cannot be skipped: the BTC row must reproduce the published
`crypto_hac_results_26d.csv` (maxlags 10) exactly.

## Spec 2 — one regime-conditional extension (next step (iii) of the OFI note)
    ret_next = a + b·OFI + d·OFI·HV + e·HV + c·ret_lag1
HV = 1 when trailing 60-minute realised volatility (std of the last 60 one-minute
returns, ending at t, so it is known at decision time) is above its IN-SAMPLE median,
else 0. The coefficient of interest is d: does OFI predict more in turbulent minutes?

## What counts as a surviving signal (decided now)
For each pair and spec, take the out-of-sample p-value of the coefficient of interest
(b for Spec 1, d for Spec 2). Apply a Holm–Bonferroni correction across the 9 pairs
within each spec (family-wise error 5%). A pair "survives" only if
  (1) Holm-adjusted out-of-sample p < 0.05, AND
  (2) the coefficient has the same sign in-sample and out-of-sample.

## Economic check (applies even to survivors)
Predicted next-minute move for a top-decile OFI minute = b × (mean OFI in the top
decile), in bps. Compare with Binance's taker fee (7.5–10 bps per side, so ~15–20 bps
round trip). A survivor whose predicted move is below the fee is "statistically real,
economically untradeable".

## Not allowed after seeing results
No new horizons, no new lags, no dropping pairs, no switching OFI definition, no
changing the HV threshold. Anything else tried later gets labelled exploratory.
