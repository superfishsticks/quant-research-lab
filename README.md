# Quant Research Lab

Self-directed research toward quantitative trading, from a mechanical engineering
background.

**Rajiv Sukesh** · B.Tech Mechanical Engineering, IIT Madras

---

## [→ Execution Cost Research](execution-research/)

A backtesting engine and an execution-algorithm study. Findings are documented
across five parts in [`docs/`](execution-research/docs/), including every
measurement error that had to be corrected to reach them.

| | what went wrong | effect |
|---|---|---|
| Bug #1 | order sizing used the day's *realised* volume — unknowable at decision time | lookahead bias in both engines |
| Bug #2 | cost metric averaged per-order ratios; a 0.1-share order outweighed a 144,386-share order | true cost understated **6.7×** |
| Bug #3 | no market-impact model, so the metric silently rewarded pure speed | "optimal" answer was always "trade fastest" |
| Bug #4 | warm-up asymmetry in the train/test split | overfitting gap inflated 17% |
| Retraction #1 | headlined a mean over 3 folds where one contributed 78% | withdrawn |
| Retraction #2 | read an interior optimum off a single path | withdrawn |
| Retraction #3 | judged a component by forecast accuracy, not by its cost | withdrawn |
| Correction #4 | reported a shortfall result as *the* finding; P&L reverses it | claim narrowed |
| Bug #5 | the order's reference price predated the signal that created the order | the move that triggered each order was booked as its execution cost |
| Bug #6 | after a signal flip, the new order inherited the old order's reference price | 35% of traded rupees scored against a stale price |
| Correction #5 | the cost metric counted only shares that traded, never the ones that did not | the headline "adaptive loses 17.2 bps" is a selection effect; total cost is 32 bps *lower* |
| Retraction #6 | "the inverted rule gets better fill prices" | an artefact of the anchoring bugs (#5, #6) |
| Retraction #7 | "realistic impact creates a best execution speed" | true only of the flawed metric; for this account total cost is lowest at the slowest rates |
| Correction #8 | used a price-displacement constant (2.28) as a cost constant | the cost constant is about 1.5 |

**Part IV (Nov 2026)** tested the simulated assumptions against real Binance trades.
**Part V (Nov 2026)** then found that the cost metric itself was incomplete. With the
untraded shares counted, no price-reactive execution rule shows a gain or loss from price
moves on an unpredictable price; rules differ in how much impact and fees they pay. A one-line
theorem, a single-order laboratory and a 1,000-path rerun all agree. See
[`docs/FINDINGS_PART_V.md`](execution-research/docs/FINDINGS_PART_V.md) and the
illustrated [`research_update_part_v.pdf`](research_update_part_v.pdf).

## [→ Signal Parameter Research](signal-research/)

Searching 34 moving-average window pairs on data built to contain no edge produces
**+11.4% in-sample and −1.6% out-of-sample**. The illusion scales with how hard
you look. In-sample ranking predicts out-of-sample ranking at **+0.003** — and
stays there even when a real edge is planted.

> Establishing that a strategy *type* works does not license fine-tuning its
> parameters.

## [→ Real Market Data](real-data/)

Live data from Twelve Data, used to check the assumptions the simulations rest on.
Real daily returns have autocorrelation ~0.00 — markets are approximately random
walks in *direction*; their structure is in volatility and volume. The strategy
beat buy-and-hold on **0 of 12** real stock/window combinations.

## [→ Market Microstructure & RL Trading](microstructure-research/)

Does order-flow imbalance (the relative volume of aggressive buys vs. sells in the
last minute) predict the next minute's return, and can a reinforcement-learning
agent turn any such edge into a strategy that survives real trading fees? Five
rounds of testing on real Binance trade-level data (up to 26 days, 24M trades) —
including a self-caught standard-error bug that reversed the conclusion twice —
land on **no validated signal, and no profitable strategy net of realistic costs
(7.5-10bps), checked across 9 assets and confirmed robust to random training seed.**

> A Q-learning agent that correctly refuses to trade because the cost outweighs a
> noisy signal is a working answer, not a failed one.

**Part IV (Nov 2026)** extended the OFI test to all 9 pairs, pre-registered and corrected
for multiple testing: 0 of 9 pass out-of-sample, and nothing is tradeable. **Part V** used
the same data to separate temporary from permanent price impact: 40 to 50% of a minute's
price push fades within the hour.

## Supporting work

| Directory | What it contains |
|---|---|
| [`time-series/`](time-series/) | Stationarity, autocorrelation and the ADF test derived by hand |
| [`data-engineering/`](data-engineering/) | pandas mechanics; a `merge_asof` lookahead demo that leaks earnings 25 days early |
| [`stochastic-processes/`](stochastic-processes/) | Brownian motion and a volatility signature plot |
| [`interactive/`](interactive/) | Browser-based trading simulator and study tools |

## Change history

See [`CHANGELOG.md`](CHANGELOG.md) and the two illustrated updates:
[`research_update_part_v.pdf`](research_update_part_v.pdf) (the current reading) and
[`research_update_part_iv.pdf`](research_update_part_iv.pdf) (kept for the record, with
its corrections marked on the first page).

## Stack

Python · pandas · NumPy · SciPy · statsmodels · Matplotlib · pytest

## What this is

A learning record, deliberately honest about being one. Several results are
negative, eight claims were corrected or retracted after being made, and the
limitations sections are written to be read.

The judgement being demonstrated is not "I built a strategy that works" — it is
that I can find the reasons one doesn't, including in my own measurements.
