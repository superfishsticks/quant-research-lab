# Findings, Part V: what the shortfall number was measuring

Part III ended with an admission: the adaptive rule's "ease" half gets worse fill prices
in every market regime, four explanations were tested, all four failed, and the cause was
left open. Part V closes it. The answer changes how the whole study should be read, so it
comes first:

> **The fill-price metric used in Parts I to IV had two anchoring bugs and one missing
> term. Once they are fixed, no execution rule shows a gain or loss from price moves
> while the price is unpredictable (to within about ±9 bps of capital, the resolution of
> 1,000 paths). Rules differ in how much they trade, and so in the impact and fees they
> pay. The headline "adaptive loses 17.2 bps" was a measurement effect.**

Every experiment below starts from a regression check: with default settings the engine
still prints the published 17.16 bps [15.60, 18.71] and the published 180.89 bps level.
The fixes are opt-in (`Config(anchor="arrival")`, `src/accounting.py`).

| | what was wrong | effect |
|---|---|---|
| Bug #5 | the order's reference price was yesterday's close, but the signal that created the order is computed from today's close | the move that triggered the signal was booked as execution cost (54 bps per order on average) |
| Bug #6 | the reference price was cleared only when the position reached its target; if the signal flipped first, the opposite order inherited the old reference | 35% of traded rupees were scored against a stale reference |
| Correction #5 | the metric counted only shares that traded and had no term for shares that did not | the fill-price gap between rules is cancelled by a term the metric never saw |
| Retraction #6 | "the inverted rule gets better fill prices" (Part III) | an artefact of the anchoring bugs: with the correct anchor it is 2.9 bps *worse* |
| Retraction #7 | "with realistic impact a best execution speed of 8 to 16% appears" (Part IV) | only in the fill-price metric; for this account total cost is lowest at the slowest rates |
| Correction #8 | Part IV used the price-displacement constant 2.28 as the engine's cost constant | a trader pays about two thirds of the displacement (half, if impact is linear) |

---

## 1. Two anchoring bugs (`experiments/16_anchor_audit.py`)

The metric compares every fill with the order's reference price `ref`, meant to be "the
price when the decision was made".

**Bug #5.** The signal on day *t* is built from day *t*'s close, and the engine trades at
that close. But `ref` was set to day *t−1*'s close. A moving-average crossover fires on a
day when the price jumped in the order's direction (68% of orders, by 54 bps on average),
so every order started with that jump already counted against it. It is not an execution
cost: no trader could have acted at yesterday's close on a signal that did not yet exist.

**Bug #6.** `ref` was reset only when the gap between target and position closed to zero.
38% of orders are cut short by the next signal flip, so the gap never closes, and the new
order in the opposite direction is measured against the old order's price.

The constant-rate rule ignores `ref` when trading, so its fills are identical under any
benchmark. Re-scoring the same fills, 300 published paths:

```
published metric (legacy anchor)                           180.89 bps per rupee traded
after fixing Bug #6 (new order at every signal flip)       137.14
after fixing Bug #5 (decision price = signal-day close)     75.66
   of which market impact actually paid                     17.50
   of which price drift between decision and fills          58.16   <- see section 2
```

## 2. The missing term (`src/accounting.py`)

Even with the right anchor, 58 of the remaining 76 bps are "price drift between decision
and fills". On a random walk that looks impossible: prices should not drift against you
on average. They do not. The orders are the ones selected.

A trend-following signal cancels a buy order when the price falls. So buy orders that keep
filling are, by construction, the ones where the price kept rising. The fills that happen
are the expensive ones; the cheap ones are cancelled before they happen. The metric
counted the first group and had no entry for the second.

The complete measure is Perold's implementation shortfall: compare the real portfolio
with a paper portfolio that gets the target position instantly, at the decision price,
for free.

```
total cost = paper final value − real final value
           = (traded shares: price paid vs decision price)
           + (untraded shares: what the paper portfolio made or lost on them)
           + fees
```

For the constant 5% rule (1,000 paths, bps of starting capital over 300 days):

```
traded shares      +844      of which impact 207, price drift 636
untraded shares    −629      the shares it never bought fell; not owning them was a gain
fees               +179
total               394      = impact 207 + fees 179 + net price effect 8
```

The 636 and the −629 are the same selection seen from both sides, and they cancel. What
this strategy really pays to trade is impact and fees: 3.9% of capital over 300 days,
against a paper profit of 5.2%.

Because every rule on a given path is compared with the same paper portfolio, **the
difference in total cost between two rules is exactly minus the difference in their P&L**
(tested in `tests/test_engine.py`). Part III's instinct that P&L was the metric that
mattered was correct, and this is why.

## 3. Why the ease rule looked bad (`experiments/17_single_order_lab.py`)

**A one-line theorem.** Whatever a rule does, at each close it leaves some part of the
order unfilled, and that leftover is fixed *before* the next day's price change happens.
The price-related cost is the leftover times that next change. If the price has no drift,
the next change is zero on average whatever the leftover is. So the expected
price-related cost of *every* speed rule is zero. A rule can change which fills happen.
It cannot change what price does next. (The theorem is about the price term only. Impact
and fees still depend on the schedule.)

All four of Part III's failed hypotheses looked for something the price does after a
favourable move. There was nothing to find.

**The laboratory.** One buy order, a driftless random walk, 200,000 paths, four worlds:

| world | ease-only, traded shares only | ease-only, untraded shares included |
|---|---|---|
| A: order always completes, no impact | +0.1 | +0.1 ± 0.3 |
| B: always completes, with impact | −1.5 | −1.5 ± 0.3 |
| C: cancelled by a coin flip unrelated to price | +15.6 | +0.1 ± 0.2 |
| D: cancelled after the price falls 2% | +13.2 | −0.0 ± 0.1 |

(bps of the order, relative to the constant rule; ± is a 95% CI)

When orders always complete, the ease rule costs the same as the constant rule (slightly
less with impact, because it spreads fills more thinly). The "penalty" appears only when
orders can end early, and only if untraded shares are left out. The mechanism: the ease
rule halves its buying exactly when the price has dipped below the decision price. Those
are the cheap fills. If the order then ends, they are never made, and the average price
of the shares that *were* bought is higher. Nothing was lost: the shares it skipped were
skipped at the price they would have been bought at.

World D also produces an artefact of the same kind and size as the engine's: the constant
rule shows a "cost" of 107 bps per rupee traded with zero impact and zero true cost. (The
exact figure depends on the 2% cancellation rule chosen for the lab. The engine's own
artefact, after the anchor fix, is 58 bps.)

## 4. The flagship comparison, complete (`experiments/18_complete_accounting.py`)

Same engine, same seeds, 1,000 paired paths, correct anchor. Each rule minus constant 5%
(95% CI; fill price in bps per rupee traded, the rest in bps of capital):

```
            fill-price metric    TOTAL cost             price moves        impact             fees
adaptive    +21.2 [+20.5,+21.9]  −32.4 [−42.1,−22.7]    +4.5 [−4.7,+13.7]  −22.0 [−22.7,−21.3]  −14.9 [−15.4,−14.5]
ease-only   +21.7 [+21.0,+22.3]  −36.1 [−45.8,−26.3]    +5.7 [−3.5,+14.9]  −26.2 [−26.9,−25.5]  −15.6 [−16.0,−15.1]
inverted     +2.9 [ +1.8, +3.9]  −32.3 [−46.3,−18.2]    +1.8 [−11.9,+15.5] −26.1 [−26.7,−25.5]   −8.0 [ −8.3, −7.6]
ramp-only    −0.2 [ −0.4, −0.0]   +3.6 [ +1.8, +5.4]    −0.8 [−2.6,+0.9]    +3.9 [ +3.8, +4.0]   +0.5 [ +0.5, +0.5]
```

* **The fill-price metric and the total cost point in opposite directions.** Adaptive has
  worse fill prices on 99% of paths and *lower* total cost by 32 bps of capital (lower on
  56% of paths; the average is what is significant).
* **The price column is indistinguishable from zero for every rule**, as the theorem says
  (CIs about ±9 bps wide; ±14 for the inverted rule). It stays that way with the drift
  switched off (`zero drift` block).
* **All of the difference is impact and fees**, and both come from trading less: adaptive
  turns over 11.0× capital against 12.0×.
* **The inverted rule's fill-price advantage is gone.** Under the legacy anchor it was
  −10.1 bps; with the correct anchor it is +2.9. Its apparent edge in Part III came from
  the anchoring bugs: the rule was reacting to, and being scored against, misplaced
  reference prices.
* The same pattern holds on the calibrated generator and under four impact models
  (section 6; 600 paths each). Adaptive's total-cost advantage ranges from −33 to −64 bps.

**Is adaptive actually better, then?** Not in any interesting sense
(`experiments/19_speed_and_capacity.py`, part b). Compared with the constant rate that
has the *same turnover* (4.1%):

```
                     total cost vs turnover-matched constant rate
                     sqrt impact C=0.6        linear impact 4.1
adaptive             +11.2 [ −5.9, +28.2]     +50.7 [+33.5, +67.8]
ease-only             +9.8 [ −5.7, +25.2]     +41.3 [+25.7, +56.9]
inverted             −18.4 [−39.6,  +2.8]     −24.8 [−46.0,  −3.5]
```

Adaptive and ease-only are no better than a slower constant rate, and worse under linear
impact, where an uneven schedule costs more. The inverted rule is marginally better in one
of its two tests (CI −46 to −4). That is one result out of six comparisons, so it is
recorded as unconfirmed.

**The honest headline.** On a signal with no edge, the "intelligent" rule is a slower
constant rule in disguise. It saves money only because it follows a worthless signal less
closely.

### What Part III got right, and what it got wrong

Part III predicted that the adaptive rule is a momentum bet and should pay once momentum
exists, then declared the prediction falsified because the fill-price penalty *grew* with
momentum. With complete accounting the prediction holds where momentum is strong (400
paths per row):

```
momentum (rho)   adaptive: fill-price metric   adaptive: price-move term    inverted: price-move term
  −0.20          +21.6                         −19.4 [−34.1,  −4.7]          +5.9 [−14.2, +25.9]
   0.00          +26.3                         −11.7 [−28.8,  +5.5]          −1.3 [−26.5, +23.8]
  +0.20          +31.8                         −17.0 [−37.6,  +3.6]          +8.5 [−23.8, +40.8]
  +0.35          +35.3                         −55.0 [−80.8, −29.3]         +48.9 [ +9.6, +88.2]
```

At strong momentum, waiting for a favourable move to continue really does pay (−55), and
the inverted rule really does lose (+49). At +0.20 neither term can be told from zero, so
the evidence is one clear row, not a trend. A likely reason the fill-price metric showed
the reverse (not tested separately) is that stronger momentum makes the selection of
which fills happen more one-sided.

One number does not fit: at rho = −0.20 the adaptive rule's price term is also slightly
negative (CI −34 to −5). Mean reversion should make waiting cost, not pay. It is one
marginal result among twelve tests, and it is left unexplained here.

## 5. How fast to trade (`experiments/19_speed_and_capacity.py`)

Part I found that faster constant rates have better fill prices and withdrew its claim of
an optimum (Retraction #2). Part IV found an optimum reappears with stronger impact while
P&L still preferred the slowest rate. Both were reading the fill-price metric:

```
constant rate        1%     2%     3%     5%     8%    12%    16%    25%
fill-price metric   247    169    122     76     49     39     36     36    (falls: faster "looks" cheaper)
total cost          264    241    286    389    502    598    660    754    (lowest at 1-2%, then rises)
```

The fill-price metric falls with speed because faster orders finish before the price has
drifted, which shrinks the selection effect. It then turns up when impact is strong
enough. That turning point is Part IV's "best speed", and it is not a cost optimum:
total cost is lowest at 1 to 2% and climbs from there.
**In total cost, 8% is worse than 5% by 113 bps [77, 148]**, the opposite of Part I's
"fixed 8% beats fixed 5% on 93% of paths".

**When does speed genuinely pay?** In the one cell of a 3×3 grid where the signal has a
strong edge to lose by waiting *and* the order is small enough that impact does not eat
it. Mean P&L by constant rate:

```
                                   1%      3%      5%      8%     25%
no edge,     15M account         −1.09   −2.47   −4.05   −5.67   −8.28    slowest is best
strong edge, 15M account         +0.08   −0.36   −1.61   −2.78   −3.29    slowest is still best
strong edge, 1.5M account        −0.28   +1.42   +2.21   +2.29   +2.28    fast wins: +2.6 pp [1.6, 3.6] over 1%
```

("strong edge" = planted momentum rho 0.35. One kind of edge and three account sizes
were tried, so this is an illustration, not a law. The 8% rate was the best of nine, but
every rate from 5% up gives the same +2.2 to +2.3%, so picking the best changes little.)
The account in this study buys 55% of a
day's volume per order. At that size, impact dominates every other consideration. This is
a capacity result: the study's question, "how should I execute this?", had the answer
"this strategy is too large for this market".

## 6. Which impact constant? (`../../microstructure-research/impact-identification/`)

Part IV's open item 2 was that its impact estimate came from the market's net flow, not
one trader's order. Three checks:

1. **Reverse causality is small at lags of a minute or more.** Past returns explain at
   most 1.0% of the variation in flow (9 coins, 20 lags). That is a share of variance, not
   a direct measure of bias, and within the same minute the direction cannot be tested.
2. **40 to 50% of the first push fades.** The same-minute response is 18 (volatilities per
   day's-volume of buying, median coin); 20 minutes later 11 remains. The permanent part
   is 10.9 [9.9, 12.4] when the model looks back 20 minutes and 9.5 when it looks back 60
   (a 20-minute model cannot show slower fading). Both are close to the plain daily
   regression (8.3 pooled), so that slope was sound. A planted-answer test recovers 10.2
   for a true 10.
3. **Displacement is not cost.** A trader buying steadily pays the *average* of the push,
   not all of it: half for linear impact, two thirds for square-root. Part IV put the
   displacement (2.28, and 8.27 linear) straight into the engine. The cost constants are
   **1.5** (square-root) or **4.1 to 5.5** (linear; the 60-minute model gives 4.7, inside
   that range). These use the permanent part only. For an order spread evenly over a day
   the temporary part adds about 1% (0.8% in the median coin, 2.6% at most), because
   each minute's slice is tiny. An order bunched into minutes would pay far more of it. At the study's 5% participation that
   is 1.5 to 2.5 times the literature value of 0.6, not 4 times.

What public data cannot do is choose between the linear and square-root shapes for a
single trader's order. That needs records of real parent orders. So the conclusions above
were run under all four models. None changes sign.

## 7. What can be claimed now

* Measured completely, none of the price-reactive rules reliably beats a constant rate
  with the same turnover on a signal with no edge. Adaptive is level with it or worse; the
  inverted rule is marginally ahead in one test of two.
* Rules that react to price show no gain or loss from price moves when the price cannot
  be predicted. This is a theorem for the price term and is confirmed to within ±9 bps.
* The cost that exists is impact plus fees. It grows with turnover and, above 2%
  participation, with speed.
* In the settings tried, trading faster paid only with a strong edge and a small order.
* The published 17.2 bps and 180.9 bps reproduce exactly and are correct descriptions of
  the old metric. They are not costs.

## The case against this reading

* **An execution desk does not choose when orders are cancelled.** If a desk is handed
  orders and judged on the price of the shares it got, the fill-price score is the
  relevant one for *that desk*, and on it the adaptive rule is worse by 21 bps. That is a
  fair reading. It still needs the anchor fixed, and 58 of the remaining 76 bps come from
  the strategy's cancellations, not from anything the desk did.
* **The paper portfolio cannot be achieved.** It fills an order worth 55% of a day's
  volume instantly and for free. Used to compare two rules it is harmless, because both
  are measured against the same paper portfolio. As a level, "394 bps of cost" mixes
  execution with the plain fact that this strategy is too big for its market.
* **With a real edge, skipped shares are a real loss.** The "nothing was lost" argument
  needs an unpredictable price. Where momentum was planted, the price term is no longer
  zero (section 4), and a fill-price score would be picking up something real.

## 8. Still open

* **Linear or square-root impact for one trader's order.** Not identifiable from public
  trade data.
* **Order-book depth.** No free source reachable from this project.
* **The rho = −0.20 anomaly** in section 4.

## The meta-lesson, fifth instance

Part III counted four cases of judging something by a metric next to the one that
mattered. This is the fifth, and the largest: a cost metric that only saw the trades that
happened. The check that would have caught it on day one is cheap. Give the metric a case
where the true cost is known to be zero (no impact, no fees, a random walk) and see
whether it reads zero. It read 107.
