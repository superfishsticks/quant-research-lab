# Changelog

## 2026-11-14: Part V, what the shortfall number was measuring

Full write-up: [`execution-research/docs/FINDINGS_PART_V.md`](execution-research/docs/FINDINGS_PART_V.md)
and the illustrated report [`research_update_part_v.pdf`](research_update_part_v.pdf).

### Found
- **Bug #5**: the order's reference price was the close *before* the signal existed.
- **Bug #6**: after a signal flip, the new order kept the old order's reference price
  (35% of traded rupees).
- **Correction #5**: the fill-price metric has no term for untraded shares. With it, the
  headline "adaptive loses 17.2 bps" becomes "adaptive's total cost is 32 bps of capital
  lower [−42, −23], because it trades 8% less". Against a turnover-matched constant rate
  it is no better.
- **Retraction #6**: the inverted rule's fill-price advantage (Part III) was an artefact
  of the anchoring bugs.
- **Retraction #7**: Part IV's "best execution speed" exists only in the fill-price metric.
- **Correction #8**: Part IV used a price-displacement constant (2.28) as the engine's
  cost constant. The cost constant is about 1.5 (square-root) or 4.1 to 5.5 (linear).
- Part III's open question (why the ease rule gets worse fill prices) is answered: a
  selection effect, shown by a one-line theorem and a single-order laboratory.

### Added
- `execution-research/src/accounting.py`: complete cost accounting (traded shares,
  untraded shares, impact, fees; they add up to paper value minus real value exactly).
- `execution-research/experiments/16` to `20`: anchor audit, single-order laboratory,
  the 1,000-path complete rerun, speed and capacity, figures.
- `microstructure-research/impact-identification/`: temporary vs permanent impact,
  reverse-causality check, displacement-to-cost conversion, with a planted-answer test.
- 6 new tests (17 total), including one that feeds the accounting a case whose true cost
  is zero.
- `execution-research/docs/FINDINGS_PART_V.md`, `research_update_part_v.pdf`.

### Changed
- `execution-research/src/engine.py`: `Config(anchor="arrival")` fixes Bugs #5 and #6.
  The default stays `"legacy"`, so every published number still reproduces exactly (rerun
  and compared); a new test pins one path's exact value. `backtest(..., trace=[])` returns the daily record the accounting needs.
- READMEs, `FINDINGS.md`, `FINDINGS_PART_III.md`, `FINDINGS_PART_IV.md`: correction notes
  pointing to Part V. Earlier text is left as written.
- `research_update_part_iv.pdf`: a correction box on the first page.
- `requirements.txt`: adds scipy and statsmodels (used since Part IV).

### Verification
Legacy mode reproduces 17.16 bps [15.60, 18.71] and 180.89 bps. The accounting identity
holds to 1e-6 bps on all 35,000 runs. The impact estimator recovers a planted answer.

## 2026-11-14: Part IV, closing the open questions with real data

Full write-up: [`execution-research/docs/FINDINGS_PART_IV.md`](execution-research/docs/FINDINGS_PART_IV.md)
and the illustrated report [`research_update_part_iv.pdf`](research_update_part_iv.pdf).

### Added
- `microstructure-research/ofi-breadth/`: Study A. `PREREGISTRATION.md` (written before
  running), `ofi_breadth.py`, results and figure. The published OFI test, run on all
  9 pairs, plus one volatility-conditional variant. 0/9 pass out-of-sample. There is a small
  SOL/DOGE reversal, and nothing tradeable.
- `microstructure-research/impact-calibration/`: Study B. `calibrate_impact.py`, results
  and figure. Estimates the engine's impact constant from real trades: C ≈ 2.28
  (95% CI 1.77–2.76), not 0.6.
- `execution-research/src/data_calibrated.py`: Study C. A generator with GARCH volatility
  clustering, persistent volume and volume–volatility coupling, fitted to real AAPL.
- `execution-research/experiments/13_check_calibrated_generator.py`: checks the generator
  against the real ranges on fresh seeds (PASS). It also computes the real AAPL/LAKE
  volume-forecast correlation (0.126 / 0.121), which the generator was not tuned to (0.134).
- `execution-research/experiments/14_rerun_under_real_assumptions.py`: Study D. The
  flagship Monte Carlo under 2 generators × 5 impact models, on shortfall and P&L,
  plus the participation sweep with paired CIs.
- `execution-research/experiments/15_make_part4_figures.py`: all Part IV figures.
- `execution-research/docs/FINDINGS_PART_IV.md`, this file, and `research_update_part_iv.pdf`.

### Changed
- `execution-research/src/engine.py`: two **backward-compatible** options.
  `Config(impact_delta=...)` sets the impact shape (default 0.5 = the old square-root
  law). `mode="inverted"` adds the Part III inverted rule, so it no longer needs its own
  copy of the engine. With defaults, every published number reproduces exactly: 11/11
  tests pass, and `05_monte_carlo.py` gives 17.16 bps [15.60, 18.71] as before.
- `execution-research/README.md`: limitations section updated with what Part IV settled.
- `microstructure-research/README.md` and the root `README.md`: link the new studies.

### Fixed
- `real-data/which_generator.py` imported a module (`adaptive_in_momentum`) that was
  never committed and `unit5_core` from the wrong folder, so it crashed when run from the
  repo. It now imports `path_mom` from `execution-research/experiments/regime_paths.py`.

### Corrected claims
- **"Real market volume autocorrelates ~0.6–0.8, so the point-in-time engine is
  handicapped unrealistically"** (execution-research README and `src/data.py`). This
  mixed lag-1 autocorrelation with forecast quality. Measured on the repo's own AAPL data,
  the trailing-20-day forecast correlates only 0.13 with actual volume. The handicap was
  mostly realistic.
- **The "calibrated generator"** that `FINDINGS_PART_III.md` and
  `real-data/which_generator.py` refer to (as used in a "Part II") has never been in
  the repo. Neither its code nor a Part II write-up appears anywhere in git history
  (checked). The sandbox wipe of 2026-08-19 is the likely cause. Results attributed to it
  cannot be reproduced from the repo. Part IV replaces it with a generator that is
  committed, validated and used for every new result.

### Verification
Studies A and D begin with a regression check against an already-published number, and
both passed exactly: the BTC OFI t-stats and the 17.16 bps headline. The 11-test suite
passes after the engine change. Study B's fitter passed a planted-answer self-test (for C
at every window; for the shape δ only up to 1-hour windows, so no daily δ is claimed), and
Study C's generator passed a held-out check on 300 unseen seeds.
