"""Unit tests for the nowcast statistics (no network)."""

import numpy as np
import pandas as pd

from src import nowcast as nc


def _periods(n: int, start_year: int = 2019) -> list[str]:
    out = []
    y, q = start_year, 1
    for _ in range(n):
        out.append(f"{y}Q{q}")
        q += 1
        if q > 4:
            q, y = 1, y + 1
    return out


def test_deseasonalized_growth_strips_seasonality_and_trend():
    # level = exp(trend) * seasonal_factor[q]; deseason QoQ growth must be ~constant.
    periods = _periods(24)
    seasonal = {1: 1.0, 2: 1.3, 3: 0.8, 4: 1.6}
    vals = [np.exp(0.03 * t) * seasonal[int(p[-1])] for t, p in enumerate(periods)]
    s = pd.Series(vals, index=periods)
    g = nc._deseasonalized_growth(s)
    assert g.std() < 1e-9          # no seasonal/trend wobble survives
    assert abs(g.mean() - 0.03) < 1e-6


def test_deseasonalized_growth_needs_min_history():
    s = pd.Series([1, 2, 3], index=_periods(3))
    assert nc._deseasonalized_growth(s).empty


def test_block_bootstrap_ci_perfect_corr_excludes_zero():
    rng = np.random.default_rng(1)
    a = rng.normal(size=40)
    lo, hi, p = nc._block_bootstrap_ci(a, a.copy())
    assert lo > 0.9 and hi <= 1.0 + 1e-9
    assert p < 0.05


def test_block_bootstrap_ci_independent_spans_zero():
    rng = np.random.default_rng(2)
    a = rng.normal(size=60)
    b = rng.normal(size=60)
    lo, hi, p = nc._block_bootstrap_ci(a, b)
    assert lo < 0 < hi              # no signal -> CI straddles zero
    assert p > 0.05
