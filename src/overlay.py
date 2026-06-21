"""APPENDIX: risk-overlay study for the UBER Mobility nowcast.

This is NOT an alpha claim. The nowcast predicts the reported KPI; here we ask the
separate, weaker question of whether *trading* on it would have helped, framed as
a risk overlay and reported with honest caveats:

  * Small sample: ~19 quarterly decisions. Sharpe CIs are wide by construction.
  * Timing: NYC's full-quarter TLC data publishes ~5-6 weeks after quarter-end,
    roughly coincident with Uber's print. We enter at quarter-end + 40 days, so
    this captures mostly *post*-print drift, not a clean pre-earnings edge.
  * Confound: the signal predicts growth *level*, not growth-vs-consensus, and
    UBER rose with Mobility through a bull market. We beta-hedge against SPY to
    strip market beta, and test against a permutation control (random signals,
    same on-rate) so "always long in an up-market" can't masquerade as skill.

Strategy: when the point-in-time nowcast predicts above-trend Mobility growth
(pred > 0), hold a beta-hedged long (UBER - beta*SPY) for the quarter; else flat.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

import config

from .data import prices as prices_mod
from .walkforward import oos_predictions

_HOLD_LAG_DAYS = 40  # quarter-end -> signal actionable (TLC publication latency)
_N_PERM = 2000
_BLOCK = 2


def _entry_dates(periods: list[str], idx: pd.Index) -> list[pd.Timestamp]:
    out = []
    for p in periods:
        qend = pd.Period(p, freq="Q").end_time
        target = qend + pd.Timedelta(days=_HOLD_LAG_DAYS)
        future = idx[idx >= target]
        out.append(future[0] if len(future) else idx[-1])
    return out


def _quarterly_returns() -> tuple[pd.DataFrame, float]:
    pred = oos_predictions()
    px = prices_mod.fetch()
    daily = px.pct_change().dropna()
    beta = float(np.polyfit(daily["SPY"], daily["UBER"], 1)[0])  # UBER ~ beta*SPY

    entries = _entry_dates(list(pred.index), px.index)
    rows = []
    for i, period in enumerate(pred.index):
        a = entries[i]
        b = entries[i + 1] if i + 1 < len(entries) else px.index[-1]
        if b <= a:
            continue
        r_u = px["UBER"].asof(b) / px["UBER"].asof(a) - 1
        r_s = px["SPY"].asof(b) / px["SPY"].asof(a) - 1
        rows.append(
            {
                "period": period,
                "on": bool(pred.loc[period, "pred"] > 0),
                "uber": r_u,
                "hedged": r_u - beta * r_s,  # market-neutral spread return
            }
        )
    return pd.DataFrame(rows).set_index("period"), beta


def _stats(q: np.ndarray) -> dict:
    """Annualized stats for a series of quarterly returns (0 = in cash)."""
    if len(q) == 0 or q.std() == 0:
        return {"ann_return": 0.0, "ann_vol": 0.0, "sharpe": 0.0, "max_dd": 0.0}
    ann_ret = q.mean() * 4
    ann_vol = q.std(ddof=1) * np.sqrt(4)
    curve = np.cumprod(1 + q)
    max_dd = float((curve / np.maximum.accumulate(curve) - 1).min())
    return {
        "ann_return": float(ann_ret),
        "ann_vol": float(ann_vol),
        "sharpe": float(ann_ret / ann_vol),
        "max_dd": max_dd,
    }


def _permutation_p(
    on: np.ndarray, hedged: np.ndarray, real_sharpe: float, rng: np.random.Generator
) -> float:
    """p-value of the total Sharpe vs random signals with the same on-rate."""
    k = int(on.sum())
    perm = np.empty(_N_PERM)
    for i in range(_N_PERM):
        mask = np.zeros(len(on), dtype=bool)
        mask[rng.choice(len(on), size=k, replace=False)] = True
        perm[i] = _stats(np.where(mask, hedged, 0.0))["sharpe"]
    return float((perm >= real_sharpe).mean())


def _bootstrap_sharpe_ci(total: np.ndarray, rng: np.random.Generator) -> list[float]:
    """95% block-bootstrap CI for the total-Sharpe."""
    nb = int(np.ceil(len(total) / _BLOCK))
    pool = np.arange(len(total) - _BLOCK + 1)
    boot = np.empty(_N_PERM)
    for i in range(_N_PERM):
        starts = rng.choice(pool, size=nb, replace=True)
        idx = np.concatenate([np.arange(s, s + _BLOCK) for s in starts])[: len(total)]
        boot[i] = _stats(total[idx])["sharpe"]
    return [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))]


def run() -> dict:
    df, beta = _quarterly_returns()
    on = df["on"].to_numpy()
    hedged = df["hedged"].to_numpy()
    deployed = hedged[on]  # only quarters we held
    total = np.where(on, hedged, 0.0)  # incl. cash-drag quarters
    rng = np.random.default_rng(0)  # one stream: permutation first, then bootstrap
    res = {
        "beta_uber_spy": beta,
        "n_quarters": int(len(df)),
        "n_on": int(on.sum()),
        "hit_rate_on": float((deployed > 0).mean()),
        "deployed": _stats(deployed),
        "total": _stats(total),
        "benchmark_always": _stats(df["hedged"].to_numpy()),
        "permutation_p": _permutation_p(on, hedged, _stats(total)["sharpe"], rng),
        "sharpe_ci95": _bootstrap_sharpe_ci(total, rng),
    }
    _report(res)
    (config.OUTPUT_DIR / "overlay.json").write_text(json.dumps(res, indent=2))
    return res


def _report(r: dict) -> None:
    print("APPENDIX — UBER Mobility nowcast risk-overlay (beta-hedged, NOT alpha)")
    print("-" * 66)
    print(
        f"  UBER beta vs SPY: {r['beta_uber_spy']:.2f}  |  "
        f"{r['n_on']}/{r['n_quarters']} quarters deployed, "
        f"hit rate {r['hit_rate_on']:.0%}"
    )
    d, t, b = r["deployed"], r["total"], r["benchmark_always"]
    print(f"  {'':14}{'ann.ret':>9}{'ann.vol':>9}{'Sharpe':>8}{'maxDD':>8}")
    for name, s in [("deployed", d), ("total(+drag)", t), ("always-long", b)]:
        print(
            f"  {name:14}{s['ann_return']:>+9.1%}{s['ann_vol']:>9.1%}"
            f"{s['sharpe']:>8.2f}{s['max_dd']:>+8.1%}"
        )
    print(
        f"  total Sharpe 95% block-bootstrap CI : "
        f"[{r['sharpe_ci95'][0]:+.2f}, {r['sharpe_ci95'][1]:+.2f}]"
    )
    print(f"  permutation p (vs random same-on-rate): {r['permutation_p']:.3f}")
    sig = r["sharpe_ci95"][0] > 0 and r["permutation_p"] < 0.05
    msg = "overlay adds risk-adjusted value" if sig else "NOT statistically established (small n)"
    print(f"  -> {msg}")


if __name__ == "__main__":
    run()
