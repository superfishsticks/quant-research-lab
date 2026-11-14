# Findings, Part IV: closing the open questions with real data

> **Corrected by [Part V](FINDINGS_PART_V.md).** Three statements below did not survive:
>
> 1. **Study D, "the headline survives".** True of the fill-price metric, which Part V
>    shows is incomplete. Counting untraded shares, the adaptive rule's total cost is
>    *lower* than the constant rule's, and only because it trades less.
> 2. **Study D, "a best speed appears".** An artefact of the same metric. Total cost is
>    lowest at the slowest rates, which is what P&L was already saying.
> 3. **Study B, "C ≈ 2.28, so 0.6 is rejected".** 2.28 measures how far the price moves.
>    The engine needs what the trader pays, which is about two thirds of that: 1.5.
>    Study D's runs at C = 2.28 and linear 8.27 therefore charged too much impact.
>
> Studies A and C stand. The text below is left as written.

Parts I–III ended with a list of things they could not settle. Most of those items
came down to one weakness: the execution study ran on **synthetic** data, with an
impact constant taken from the literature and volume that was pure noise. Part IV
uses the real Binance trade data collected for the microstructure work
(9 pairs, 26 days, Aug 31 – Sep 25 2026) to close as many of those items as possible.

Where a study touches published work (A and D), it starts with a **regression check**:
before changing anything, the old published number has to come out exactly the same.
Both passed exactly. Studies B and C measure new things, so they rely on a
planted-answer self-test (B) and a held-out validation on unseen seeds (C) instead.

| Study | Open question it closes | Answer |
|---|---|---|
| A | OFI next step (ii)/(iii): is the null result BTC-specific? Does OFI work only in volatile minutes? | **0 of 9 pairs** pass the pre-registered out-of-sample test, plain or volatility-conditional. SOL and DOGE show a small, consistent reversal (significant on the full sample, not out-of-sample). It is ≤ 0.34 bps, so there is no tradeable edge. |
| B | Limitation: "`C = 0.6` is a literature value, not calibrated" | On real trades the square-root-form constant is **C ≈ 2.28** (95% CI 1.77–2.76) at the daily scale, measured from aggregate net flow (a rough proxy for one trader's order). On that measure 0.6 is rejected. At hour-scale windows the response looks closer to a straight line than a square root. |
| C | Limitation: "volume is drawn iid" plus the claim that a real volume forecast would correlate 0.6–0.8 | Built and checked a generator with real volatility and volume behaviour. **The 0.6–0.8 claim was wrong**: on real AAPL the trailing-20-day forecast correlates only **0.13** with actual volume. |
| D | Does the headline (adaptive loses 17.2 bps) survive realistic assumptions? Retraction #2: is there a "best speed"? | **The headline survives**: +17.2 to +18.4 bps, significant in all 10 conditions. With real impact a best speed **does** appear (8–16% of volume). But P&L still prefers the slowest rate tested, so the two metrics disagree again. |

---

## Study A: OFI on all nine pairs (`../../microstructure-research/ofi-breadth/`)

The test, threshold and multiple-testing correction were written down **before** any
number was computed (`PREREGISTRATION.md`). The published BTC Pass-5 regression was
then run unchanged on the 8 other pairs.

* BTC reproduces the published t-stats exactly (in-sample 0.23, out-of-sample 1.78).
* **Out of sample, 0 of 9 pass** the Holm-corrected bar. Holm is a correction that
  raises the bar because 9 tests were run: with 9 tries, a |t| of about 2.77 is
  needed, not 1.96.
* **In sample, 4 of 9 look "significant"** (SOL −2.80, XRP −2.52, ADA −2.76,
  DOGE −3.03). That is exactly the trap: XRP and ADA flip sign out of sample.
* Economically there is nothing to trade anyway. The predicted next-minute move in a
  top-10% OFI minute is **≤ 0.34 bps**, against a 15–20 bps round-trip fee.
* **One wrinkle: SOL and DOGE.** Their coefficient is negative and about the same size in
  both halves (SOL −3.4 vs −3.1, DOGE −4.0 vs −2.9, ×10⁻⁵). On the full sample it is
  significant (p = 0.0022, 0.0023, which would pass a 9-test Holm bar). On the held-out 30%
  alone it is not (t = −1.41, −1.01), and a 30% slice has less power. Honest reading: a
  small short-term **reversal** in two coins. The likely cause is bid-ask bounce (an
  inference, not tested): a buy-dominated minute closes on the ask, and the next print
  slips back toward the middle.
* The volatility-conditional version ("OFI only works in turbulent minutes") also gives
  **0 of 9**. Its one raw p < 0.05 (BTC, p = 0.04) has the opposite sign in-sample
  and does not survive the correction.

**No tradeable OFI edge exists in this data:** nothing passes the pre-registered test, and
the one consistent pattern is about 50× smaller than the fee. Confirming the SOL/DOGE reversal
as real would take more out-of-sample days. It would not change the trading answer.

## Study B: what impact constant do real trades imply? (`../../microstructure-research/impact-calibration/`)

The engine charges `impact = C · σ · (q/V)^0.5`. Here σ is the day's volatility,
q is your shares and V is the day's volume. A single trader's orders are invisible
in public data, so the market's **net** aggressive flow Q is treated as if it were one
order. The fit is `move/σ = C · sign(Q) · |Q/V|^δ`, run at window lengths from
1 minute to 1 day.

* **Self-test first.** A known law (C = 0.6, δ = 0.5) was planted into data with the
  real x-values and noise level, 200 times. The C fit with δ fixed at 0.5 recovers 0.6
  at every window. The free-δ fit recovers the shape up to 1-hour windows, but **not at
  the daily scale**, where its estimates ranged from −0.26 to 2.40. So no shape claim
  is made at the daily scale.
* **Daily C (square-root form) = 2.28**, with a day-block bootstrap 95% CI of
  [1.77, 2.76]. The self-test shows that if the truth were 0.6, an estimate above 1.18
  would happen only 5% of the time.
* C rises with the window: 0.76 (1 min), 0.89, 1.04, 1.28 (1 h), 1.55, 2.28 (1 day).
* The shape exponent rises from 0.53 (1 min) to **0.89 at 1 h** (CI [0.81, 0.96]). At the
  hour scale, aggregate net flow behaves closer to linear than to a square root. (Linear
  fits also have slightly higher R² from 15-minute windows up, but those gaps are small
  and were not tested, so the shape claim rests on δ, and only up to 1 hour.)
* Assets differ a lot: per-asset daily C runs from 0.43 (XRP) to 3.6 (SOL). Two assets
  (XRP, AVAX) show essentially no relation, with R² ≈ 0.

**Caveat, stated plainly.** This measures the market's response to *everyone's* net
flow. That is not the same as the response to *one* trader's order (a "metaorder").
The two can differ because traders also react to price moves, so causation runs both
ways. σ is also measured on the same day whose move it scales. And C keeps rising with the
window, which itself says the square-root form does not fully fit. Treat 2.28 as "the realistic order of magnitude is several times 0.6", not as a
precise number. The data is also crypto, not the equities the engine imagines. And
real daily imbalances are mostly small (median |Q/V| 3.5%, 99th percentile 16%),
while the engine trades up to 25% of volume. The top of that range is extrapolation.

## Study C: a generator with real volatility and volume behaviour (`src/data_calibrated.py`)

The "calibrated generator" that Part III refers to has never been in the repo; its code
and the Part II write-up are absent from all of git history (see CHANGELOG). This rebuilds
one in the open. Returns follow GARCH(1,1), meaning today's volatility depends on
yesterday's move. Log volume is persistent and rises on big-move days. It was fitted
to the AAPL data already in `real-data/liquidity_test.py` and checked on 300 **fresh**
seeds (`experiments/13`). That is a stability check: the targets are the ones it was tuned
to. The independent check is the forecast correlation below, which it was never tuned to.

| statistic | real range | original | calibrated |
|---|---|---|---|
| return ACF (direction) | ~0 | −0.003 | −0.001 |
| \|return\| ACF (vol clustering) | 0.03–0.14 | 0.003 | 0.073 |
| log-volume ACF | 0.37–0.64 | 0.001 | 0.436 |
| corr(log V, \|r\|) | 0.48–0.57 | 0.002 | 0.564 |
| sd(log V) | 0.30–0.36 | 0.586 | 0.333 |

**A correction.** The README said the volume-forecast handicap was unrealistic
because "real volume autocorrelates ~0.6–0.8". That mixed up two quantities. Lag-1
autocorrelation is one. How well the engine's **trailing 20-day average** predicts
today's volume is the other. On real AAPL the second is **0.13** (LAKE 0.12; with ~130
days neither is clearly above zero), computed in `experiments/13`, and the
calibrated generator reproduces 0.134 without being fitted to it. The forecast is
weak in real markets too, so the handicap was mostly realistic.

## Study D: the flagship result under realistic assumptions (`experiments/14`)

The same 300 paired paths and the same seeds, run under 2 generators × 5 impact
models (C = 0.6, 1.0, 2.28, 2.76 square-root, and a linear λ = 8.27). Both metrics
were recorded.

* **Regression check:** original generator with C = 0.6 gives 17.16 bps
  [15.60, 18.71], 94.7% of paths. That is identical to the published result.
* **Adaptive vs constant 5% (shortfall):** +17.2 to +18.4 bps in **all 10 conditions**,
  all significant. The headline is not an artefact of the impact constant or the
  volume model.
* **Inverted rule:** better in every condition, and **its advantage grows** as impact gets
  more realistic. On the original generator it goes from −9.5 (C = 0.6) to −21.6 bps
  (linear); on the calibrated one, from −8.5 to −17.8.
* **Ramp-only** (the "neutral" half of the adaptive rule) flips from −1.0 to +0.3…+2.8
  bps, because speeding up costs more when impact is stronger.
* **P&L** keeps Part III's ordering: adaptive +0.2…+0.7 pp, inverted +0.4…+2.5 pp.
* **Retraction #2 resolved.** At C = 0.6, trading faster is always cheaper, so there is
  no interior optimum. Retraction #2 predicted that one would only appear at C ≥ 2, and
  Study B measures C ≈ 2.28. With real impact a **best speed appears**: 12–16% of volume
  (square-root, C = 2.28–2.76) or 8% (linear). The best speed beats 25% by 4–87 bps,
  with paired CIs that exclude 0. (The 12% figure matches the single-path
  optimum that Retraction #2 withdrew. That is a coincidence of level, not a rescue of
  the method: one path still cannot support it.)
* **But P&L wants the slowest rate tested (3%) in every condition**, including
  C = 0.6. Shortfall and P&L disagree about speed the same way Part III found they
  disagree about rules. Trading slowly leaves the strategy under-invested, and that
  is cheap when the signal has no edge.
* Swapping the original generator for the calibrated one moves the paired comparisons
  by at most 3.8 bps (most by under 2), and no sign changes. Two 'significant' labels on the
  ramp-only rule (effects of about 1 bp) do not survive the switch. The volume limitation
  was real but immaterial.

## What is still open

1. **Why the "ease" half of the adaptive rule loses** (Part III §1: four hypotheses
   tested, all failed). It is still unexplained. It is robust to impact and volume
   realism, which rules out "it's an artefact of the toy model" as the explanation.
2. **Metaorder-level impact.** A precise C needs a dataset of known parent orders
   (proprietary) or a cleverer identification strategy than net flow.
3. **Order-book depth (L2).** Still not available from any free source this project
   can reach.
