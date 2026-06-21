"""The nowcast test: does NYC trip growth lead the reported national KPI?

Methodology bar (carried from the hospitality project):
  * Levels-of-YoY correlation is co-trend inflated and OVER-states fit. We report
    it only as a foil. The honest headline is the correlation of *deseasonalized
    QoQ growth* (first difference of log, seasonal factor removed) -- a roughly
    stationary series where shared trend no longer manufactures correlation.
  * Inference by PAIRED block bootstrap (2-quarter ~ 6-month blocks), because
    quarters within a fiscal year cluster; naive iid p-values would be too small.
  * Report n, the lead/lag in quarters, the headline r, its 95% CI, and whether
    that CI excludes zero. A bridge only "counts" for the L/S book if it does.

Bridges tested:
  UBER: NYC Uber dispatched trips  ->  reported global total Trips
        (imperfect: reported Trips include Eats; NYC is Mobility only)
  LYFT: NYC Lyft dispatched trips  ->  reported Rides (both pure rideshare)
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import config

from .analysis import nyc_quarterly
from .data import trends

# Each bridge: a free signal -> a reported KPI. "nyc" bridges use NYC TLC trip
# growth; "trends" bridges use Google search interest (the only proxy we have for
# DoorDash, which has no municipal volume dataset).
_BRIDGES = [
    {"label": "UBER total Trips", "signal": "nyc", "ticker": "UBER", "metric": "total_trips"},
    {
        "label": "UBER total Trips (ex-COVID)",
        "signal": "nyc",
        "ticker": "UBER",
        "metric": "total_trips",
        "since": "2021Q1",
    },
    {
        "label": "UBER Mobility GB",
        "signal": "nyc",
        "ticker": "UBER",
        "metric": "mobility_gross_bookings",
    },
    {
        "label": "UBER Mobility GB (ex-COVID)",
        "signal": "nyc",
        "ticker": "UBER",
        "metric": "mobility_gross_bookings",
        "since": "2021Q1",
    },
    {"label": "LYFT Rides", "signal": "nyc", "ticker": "LYFT", "metric": "rides"},
    {
        "label": "DASH Total Orders (Trends)",
        "signal": "trends",
        "ticker": "DASH",
        "metric": "total_orders",
    },
    {
        "label": "DASH Marketplace GOV (Trends)",
        "signal": "trends",
        "ticker": "DASH",
        "metric": "marketplace_gov",
    },
]
_N_BOOT = 5000
_BLOCK = 2  # quarters per bootstrap block (~6 months)


def _reported_series(ticker: str, metric: str) -> pd.Series:
    kpi = pd.read_csv(config.DATA_DIR / "kpi_ground_truth.csv")
    kpi = kpi[kpi["verified"] & (kpi["ticker"] == ticker) & (kpi["metric"] == metric)]
    return kpi.set_index("period")["value"].sort_index()


def _deseasonalized_growth(s: pd.Series) -> pd.Series:
    """QoQ log-growth of a seasonally-adjusted series.

    Seasonal factor from an OLS of log-level on a linear trend + quarter dummies
    (uses every observation -- no moving-average edge loss, which matters for the
    short Lyft history). We remove only the seasonal part, then first-difference
    the logs so any remaining shared trend cannot inflate the correlation.
    """
    s = s.dropna()
    if len(s) < 6:
        return pd.Series(dtype=float)
    y = np.log(s.to_numpy())
    n = len(y)
    t = np.arange(n)
    q = np.array([int(p[-1]) for p in s.index])
    dummies = np.column_stack([(q == k).astype(float) for k in (2, 3, 4)])
    x = np.column_stack([np.ones(n), t, dummies])
    beta, *_ = np.linalg.lstsq(x, y, rcond=None)
    seasonal = dummies @ beta[2:]  # quarter effect only
    deseason = y - seasonal
    return pd.Series(np.diff(deseason), index=s.index[1:])  # QoQ log-growth


def _block_bootstrap_ci(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float]:
    """95% CI and one-sided p-value for corr(a, b) via paired block bootstrap."""
    m = len(a)
    rng = np.random.default_rng(0)
    n_blocks = int(np.ceil(m / _BLOCK))
    starts_pool = np.arange(m - _BLOCK + 1)
    rs = np.empty(_N_BOOT)
    for i in range(_N_BOOT):
        starts = rng.choice(starts_pool, size=n_blocks, replace=True)
        idx = np.concatenate([np.arange(s, s + _BLOCK) for s in starts])[:m]
        aa, bb = a[idx], b[idx]
        rs[i] = np.corrcoef(aa, bb)[0, 1] if aa.std() and bb.std() else 0.0
    rs = rs[~np.isnan(rs)]
    lo, hi = np.percentile(rs, [2.5, 97.5])
    p = 2 * min((rs <= 0).mean(), (rs >= 0).mean())  # two-sided
    return lo, hi, p


def _signal_series(bridge: dict) -> pd.Series:
    if bridge["signal"] == "nyc":
        return nyc_quarterly()[f"{bridge['ticker']}_trips"]
    return trends.quarterly(bridge["ticker"])  # "trends"


def _lag_correlations(gn: pd.Series, gr: pd.Series) -> dict:
    """corr(signal[t], reported[t+lag]) for lag in {-1,0,1}, n>=5 only.

    We report the scan for transparency but the headline is lag 0 (the
    contemporaneous nowcast) -- picking the best lag would inflate a marginal
    signal via multiple comparisons on a short sample.
    """
    lags = {}
    for lag in (-1, 0, 1):
        pair = pd.DataFrame({"sig": gn, "rep": gr.shift(-lag)}).dropna()
        if len(pair) >= 5:
            lags[lag] = (pair["sig"].corr(pair["rep"]), len(pair))
    return lags


def _bridge_result(bridge: dict, since, n_quarters: int, yoy_r: float, lags: dict) -> dict:
    head_r, head_n = lags.get(0, (np.nan, 0))
    return {
        "label": bridge["label"],
        "company": bridge["ticker"],
        "signal": bridge["signal"],
        "metric": bridge["metric"],
        "since": since,
        "n_quarters": int(n_quarters),
        "yoy_levels_r": float(yoy_r),
        "deseason_best_lag": 0,
        "deseason_r": float(head_r) if not np.isnan(head_r) else None,
        "deseason_n": head_n,
        "lags": {k: (float(r), n) for k, (r, n) in lags.items()},
    }


def test_bridge(bridge: dict) -> dict:
    since = bridge.get("since")
    sig = _signal_series(bridge)
    rep = _reported_series(bridge["ticker"], bridge["metric"])
    common = sig.index.intersection(rep.index)
    if since is not None:
        common = common[common >= since]
    sig, rep = sig.loc[common], rep.loc[common]
    # Foil: inflated levels-of-YoY correlation.
    yoy = pd.DataFrame({"sig": sig.pct_change(4), "rep": rep.pct_change(4)}).dropna()
    yoy_r = yoy["sig"].corr(yoy["rep"]) if len(yoy) >= 4 else np.nan
    gn, gr = _deseasonalized_growth(sig), _deseasonalized_growth(rep)
    lags = _lag_correlations(gn, gr)
    res = _bridge_result(bridge, since, len(common), yoy_r, lags)
    if res["deseason_n"] >= 5 and res["deseason_r"] is not None:
        pair = pd.DataFrame({"sig": gn, "rep": gr}).dropna()  # lag-0 headline
        lo, hi, p = _block_bootstrap_ci(pair["sig"].to_numpy(), pair["rep"].to_numpy())
        res.update(
            ci95=[float(lo), float(hi)],
            p_value=float(p),
            ci_excludes_zero=bool(lo > 0 or hi < 0),
        )
    return res


def _report(r: dict) -> None:
    src = "NYC trips" if r["signal"] == "nyc" else "Trends"
    print(f"\n===== {r['label']}: {src} -> {r['company']} {r['metric']} =====")
    print(f"  overlap: n = {r['n_quarters']} quarters")
    print(f"  levels-of-YoY r        = {r['yoy_levels_r']:+.2f}   (co-trend inflated; foil only)")
    if r["deseason_r"] is None:
        print("  deseasonalized growth  = insufficient history for a read")
        return
    print(
        f"  deseasonalized QoQ r   = {r['deseason_r']:+.2f}   "
        f"(HEADLINE, lag={r['deseason_best_lag']}q, n={r['deseason_n']})"
    )
    if "ci95" in r:
        lo, hi = r["ci95"]
        verdict = "EXCLUDES 0 (signal)" if r["ci_excludes_zero"] else "includes 0 (no signal)"
        print(f"  95% block-bootstrap CI = [{lo:+.2f}, {hi:+.2f}]   p={r['p_value']:.3f}")
        print(f"  -> {verdict}")


def run() -> list[dict]:
    results = [test_bridge(b) for b in _BRIDGES]
    for r in results:
        _report(r)

    print("\n" + "=" * 60)
    print("SUMMARY (deseasonalized QoQ growth — the honest read)")
    print("=" * 60)
    for r in results:
        rr = r.get("deseason_r")
        rr_s = f"{rr:+.2f}" if rr is not None else "  n/a"
        ci = r.get("ci95")
        ci_s = f"[{ci[0]:+.2f},{ci[1]:+.2f}]" if ci else "      —      "
        flag = "SIGNAL" if r.get("ci_excludes_zero") else "none"
        print(f"  {r['label']:30} r={rr_s}  CI={ci_s}  n={r['deseason_n']:>2}  {flag}")

    import json

    out = config.OUTPUT_DIR / "nowcast_results.json"
    out.write_text(json.dumps(results, indent=2))
    print(f"\nWrote {out}")
    return results


if __name__ == "__main__":
    run()
