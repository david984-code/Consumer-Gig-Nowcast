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

# Each bridge: a NYC trip series -> a reported KPI. The Mobility-GB rows test the
# hypothesis that total Trips were too diluted by Eats; ex-COVID rows test whether
# anything survives once the 2020 common shock is removed.
_BRIDGES = [
    {"label": "UBER total Trips", "nyc": "UBER", "metric": "total_trips"},
    {"label": "UBER total Trips (ex-COVID)", "nyc": "UBER",
     "metric": "total_trips", "since": "2021Q1"},
    {"label": "UBER Mobility GB", "nyc": "UBER", "metric": "mobility_gross_bookings"},
    {"label": "UBER Mobility GB (ex-COVID)", "nyc": "UBER",
     "metric": "mobility_gross_bookings", "since": "2021Q1"},
    {"label": "LYFT Rides", "nyc": "LYFT", "metric": "rides"},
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


def test_bridge(bridge: dict) -> dict:
    co, metric = bridge["nyc"], bridge["metric"]
    since = bridge.get("since")
    nyc = nyc_quarterly()[f"{co}_trips"]
    rep = _reported_series(co, metric)
    common = nyc.index.intersection(rep.index)
    if since is not None:
        common = common[common >= since]
    nyc, rep = nyc.loc[common], rep.loc[common]

    # Foil: inflated levels-of-YoY correlation.
    yoy = pd.DataFrame({"nyc": nyc.pct_change(4), "rep": rep.pct_change(4)}).dropna()
    yoy_r = yoy["nyc"].corr(yoy["rep"]) if len(yoy) >= 4 else np.nan

    # Honest: deseasonalized QoQ growth, with a lead/lag scan.
    gn = _deseasonalized_growth(nyc)
    gr = _deseasonalized_growth(rep)
    best = {"lag": 0, "r": np.nan, "n": 0}
    lags = {}
    for lag in (-1, 0, 1):  # NYC[t] vs reported[t+lag]
        pair = pd.DataFrame({"nyc": gn, "rep": gr.shift(-lag)}).dropna()
        if len(pair) >= 5:
            r = pair["nyc"].corr(pair["rep"])
            lags[lag] = (r, len(pair))
            if np.isnan(best["r"]) or abs(r) > abs(best["r"]):
                best = {"lag": lag, "r": r, "n": len(pair)}

    res: dict[str, object] = {
        "label": bridge["label"],
        "company": co,
        "metric": metric,
        "since": since,
        "n_quarters": int(len(common)),
        "yoy_levels_r": float(yoy_r),
        "deseason_best_lag": best["lag"],
        "deseason_r": float(best["r"]) if not np.isnan(best["r"]) else None,
        "deseason_n": best["n"],
        "lags": {k: (float(r), n) for k, (r, n) in lags.items()},
    }
    if best["n"] >= 5 and not np.isnan(best["r"]):
        pair = pd.DataFrame({"nyc": gn, "rep": gr.shift(-best["lag"])}).dropna()
        lo, hi, p = _block_bootstrap_ci(pair["nyc"].to_numpy(), pair["rep"].to_numpy())
        res.update(ci95=[float(lo), float(hi)], p_value=float(p),
                   ci_excludes_zero=bool(lo > 0 or hi < 0))
    return res


def _report(r: dict) -> None:
    print(f"\n===== {r['label']}: NYC {r['company']} trips -> {r['metric']} =====")
    print(f"  overlap: n = {r['n_quarters']} quarters")
    print(f"  levels-of-YoY r        = {r['yoy_levels_r']:+.2f}   "
          f"(co-trend inflated; foil only)")
    if r["deseason_r"] is None:
        print("  deseasonalized growth  = insufficient history for a read")
        return
    print(f"  deseasonalized QoQ r   = {r['deseason_r']:+.2f}   "
          f"(HEADLINE, lag={r['deseason_best_lag']}q, n={r['deseason_n']})")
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
