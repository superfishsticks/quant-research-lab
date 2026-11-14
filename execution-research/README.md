# Execution Cost Research

A backtesting engine built to answer one question: **does an "intelligent"
adaptive execution algorithm actually beat a dumb constant one?**

The first answer was "no, it loses". Five rounds of tearing down my own measurement
later, the answer is that the question was being scored with the wrong ruler: measured
completely, the adaptive rule is a slower constant rule in disguise, and reacting to
price earns nothing on a price that cannot be predicted. That process is documented
in [`docs/`](docs/), ending with [`FINDINGS_PART_V.md`](docs/FINDINGS_PART_V.md). It is
the part worth reading.

## Result

> **Read this first (Part V, November 2026).** The headline below was measured with a
> metric that looked only at the shares that traded. It had two anchoring bugs and no
> term for shares that were *not* traded. Measured completely, the adaptive rule does not
> lose: its worse fill prices (+21 bps per rupee traded) are cancelled by what it saved on
> the shares it never bought, and its **total cost is 32 bps of capital lower**
> [−42, −23], only because it trades 8% less. Against a constant rate with the same
> turnover it is no better. The full account is in
> [`docs/FINDINGS_PART_V.md`](docs/FINDINGS_PART_V.md). The original result is kept below
> because it reproduces exactly and because how it went wrong is the most useful thing here.

![What the published number was made of](results/fig6_anchor_waterfall.png)

![Complete accounting](results/fig8_complete_accounting.png)

### The original headline (Parts I to IV)

![Monte Carlo](results/fig1_monte_carlo.png)

An urgency-based adaptive execution rule gets worse fill prices than a constant
participation rate by **17.2 bps** (95% CI [15.6, 18.7]), on **94.7% of 300 independent
paired paths**.

Ablation locates essentially all of that gap in one half of the rule:

![Ablation](results/fig2_ablation.png)

The "ramp" component (speed up when the market moves against you) is roughly
neutral. The "ease" component (slow down when it moves in your favour) is where the gap
comes from. Parts I to III read this as a failed bet on momentum. Part V shows it is a
selection effect: the ease rule skips the cheapest fills, the signal then cancels the
order, and a metric that only counts traded shares records a higher average price.

## Design

The rule everything else depends on — the **strategy** decides *what position to
hold*; the **execution algorithm** decides *how fast to get there*. They meet in
exactly one line:

```python
Q = min(|target - held|, participation * volume_forecast, realism_cap)
#        └── strategy ──┘  └──── execution algorithm ────┘  └─ physics ─┘
```

Keeping those separable is what made every experiment possible: each varies one
side while holding the other fixed.

## Layout

```
src/
  data.py        synthetic OHLCV with point-in-time-safe columns
  signals.py     MA crossover, z-score reversion, ACF from the definition
  engine.py      event-driven backtest, participation caps, square-root impact
  metrics.py     implementation shortfall (and the broken version, kept on purpose)
  accounting.py  complete cost accounting: traded shares, untraded shares, impact, fees
  validation.py  walk-forward and paired Monte Carlo
experiments/
  01_order_size_vs_liquidity.py   when does the volume cap actually bind?
  02_lookahead_audit.py           biased vs point-in-time engines
  03_metric_correction.py         the equal-weighting bug, demonstrated
  04_walk_forward.py              3 folds, and why that is not enough
  05_monte_carlo.py               300 paths, paired, with ablation
  06_make_figures.py              README figures
  08-12                           Part III: regimes, the inverted rule, shortfall vs P&L
  13-15                           Part IV: calibrated generator, rerun under real assumptions
  16_anchor_audit.py              Part V: Bugs #5 and #6 in the reference price
  17_single_order_lab.py          Part V: why the ease rule looked bad (theorem + lab)
  18_complete_accounting.py       Part V: the flagship comparison with nothing left out
  19_speed_and_capacity.py        Part V: speed under both metrics; when speed pays
tests/
  test_engine.py                  17 tests, several are regression guards for real bugs
```

## Running it

```bash
pip install -r ../requirements.txt
cd execution-research
python experiments/05_monte_carlo.py     # the headline result
python experiments/18_complete_accounting.py   # the corrected result (~4 min)
python -m pytest tests/ -q               # or: python tests/test_engine.py
```

Everything is seeded and self-contained — no external data required, and
`test_monte_carlo_is_reproducible` enforces that.

## Honest limitations

- **Synthetic data.** Prices are simulated. That buys statistical power (hundreds of
  independent paths) at the cost of realism. Part IV tested the two biggest synthetic
  assumptions against real data: realistic volume changes no verdict, and the impact
  constant matters only for magnitudes.
- **The impact constant is known only to a factor of about two.** Real Binance trades put
  the engine's cost constant at 1.5 (square-root form) or 4.1 to 5.5 (linear), against the
  0.6 used originally. Public data cannot tell the two shapes apart for a single trader's
  order. Every Part V conclusion was run under all four and none changes sign.
- **The account is too large for its market.** Each order is about 55% of a day's volume,
  so impact dominates. Part V shows speed only pays for a much smaller account with a real
  edge.
- **The signal has no edge by design.** That isolates execution from strategy, but it also
  means "follow the signal less" won on cost in every setting tested.
- **Monte Carlo removes sampling error, not model error.** Nothing here supports a
  claim about real markets.
