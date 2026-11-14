"""Failable check for Study C: on FRESH seeds (not used in fitting), the calibrated
generator's median statistics must land inside the real ranges measured in the repo;
the original make_path is shown alongside for contrast."""
import contextlib
import io
import os
import sys

import _common
import numpy as np
import pandas as pd
from src.data_calibrated import make_path_calibrated, summarize, PHI, GAMMA, ETA_SD
from src.data import make_path

REAL = {  # (low, high) from real-data/README.md (AAPL/KO/SPY) and AAPL recomputed here
    "ret_acf": (-0.09, 0.09),          # ~0 within the +/-0.16 noise band of 146 obs
    "absret_acf": (0.03, 0.14),
    "logv_acf": (0.37, 0.64),
    "corr_logv_absret": (0.48, 0.57),
    "sd_logv": (0.30, 0.36),           # AAPL 0.33 +/- 10%
}
seeds = range(5000, 5300)
cal = summarize(make_path_calibrated, seeds)
orig = summarize(make_path, seeds)
rows = []
for k, (lo, hi) in REAL.items():
    rows.append(dict(stat=k, real_low=lo, real_high=hi, original=round(orig[k], 3),
                     calibrated=round(cal[k], 3), calibrated_in_range=lo <= cal[k] <= hi))
# The forecast-quality number for REAL data, computed here rather than typed in: the
# engine's own forecast (trailing 20-day mean volume) vs actual volume, on the real AAPL
# and LAKE series stored in real-data/liquidity_test.py.
sys.path.insert(0, os.path.join(os.path.dirname(_common.RESULTS), "..", "real-data"))
with contextlib.redirect_stdout(io.StringIO()):          # that module prints on import
    import liquidity_test as lt
real_fc = {}
for name in ("AAPL", "LAKE"):
    v = np.array([row[1] for row in getattr(lt, name)], float)
    fc = np.array([v[i - 20:i].mean() for i in range(20, len(v))])
    real_fc[name] = float(np.corrcoef(fc, v[20:])[0, 1])
print("real trailing-20d forecast vs actual volume:", {k: round(x, 3) for k, x in real_fc.items()})
rows.append(dict(stat="fcst_corr (trailing-20d volume forecast vs actual)",
                 real_low=round(min(real_fc.values()), 3), real_high=round(max(real_fc.values()), 3),
                 original=round(orig["fcst_corr"], 3), calibrated=round(cal["fcst_corr"], 3),
                 calibrated_in_range=None))
out = pd.DataFrame(rows)
print(f"frozen params: phi={PHI} gamma={GAMMA} eta_sd={ETA_SD}\n")
print(out.to_string(index=False))
out.to_csv(f"{_common.RESULTS}/13_generator_check.csv", index=False)
ok = out["calibrated_in_range"].dropna().all()
print("\nPASS" if ok else "\nFAIL")
sys.exit(0 if ok else 1)
