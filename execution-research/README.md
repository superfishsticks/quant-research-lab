# Execution Cost Research

A backtesting engine built to answer one question: **does an "intelligent"
adaptive execution algorithm actually beat a dumb constant one?**

The answer turned out to be no — but arriving at a *trustworthy* no took four
rounds of tearing down my own measurement. That process is documented in
[`docs/FINDINGS.md`](docs/FINDINGS.md), which is the part worth reading.

## Result

![Monte Carlo](results/fig1_monte_carlo.png)

An urgency-based adaptive execution rule underperforms a constant participation
rate by **17.2 bps** (95% CI [15.6, 18.7]), losing on **94.7% of 300 independent
paired paths**.

Ablation locates essentially all of the damage in one half of the rule:

![Ablation](results/fig2_ablation.png)

The "ramp" component (speed up when the market moves against you) is roughly
neutral. The "ease" component (slow down when it moves in your favour) is the
problem: it is a large asymmetric intervention betting on momentum that this
series does not have.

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
  validation.py  walk-forward and paired Monte Carlo
experiments/
  01_order_size_vs_liquidity.py   when does the volume cap actually bind?
  02_lookahead_audit.py           biased vs point-in-time engines
  03_metric_correction.py         the equal-weighting bug, demonstrated
  04_walk_forward.py              3 folds, and why that is not enough
  05_monte_carlo.py               300 paths, paired, with ablation
  06_make_figures.py              README figures
tests/
  test_engine.py                  11 tests, several are regression guards for real bugs
```

## Running it

```bash
pip install -r ../requirements.txt
cd execution-research
python experiments/05_monte_carlo.py     # the headline result
python -m pytest tests/ -q               # or: python tests/test_engine.py
```

Everything is seeded and self-contained — no external data required, and
`test_monte_carlo_is_reproducible` enforces that.

## Honest limitations

- **Synthetic data.** No real market data was available in the build environment.
  This buys statistical power (hundreds of independent realisations) at the cost
  of realism. *Part IV tested the two biggest synthetic assumptions against real data,
  listed below.*
- ~~**Volume is drawn iid**, so the point-in-time engine here is handicapped
  unrealistically.~~ **Settled in Part IV.** A calibrated generator with real volume
  persistence (`src/data_calibrated.py`) changes the paired results by at most 3.8 bps
  and no verdict. The old claim that real volume forecasts correlate 0.6–0.8 was wrong:
  on real AAPL the trailing-20-day forecast correlates **0.13**.
- ~~**The impact constant `C = 0.6` is a literature value**, not calibrated.~~
  **Settled in Part IV.** Real Binance trades imply C ≈ **2.28** (95% CI 1.77–2.76),
  measured from aggregate net flow, a rough proxy for one trader's impact.
  At that level the adaptive rule still loses (+17.8 bps), and a best participation
  rate (8–16%) appears. See [`docs/FINDINGS_PART_IV.md`](docs/FINDINGS_PART_IV.md).
- **Monte Carlo removes sampling error, not model error.** Nothing here supports a
  claim about real markets.
- **Still open:** why the "ease" half of the rule loses (Part III §1), and metaorder-level
  impact (needs data on individual parent orders).
