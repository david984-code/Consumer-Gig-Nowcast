"""Out-of-sample walk-forward test of the UBER Mobility nowcast.

In-sample r=0.85 is necessary but not sufficient. Here we do a rolling-origin
(expanding-window) test that mimics real use: at each quarter t we know only data
through t, fit everything on the training window, and nowcast reported Mobility-GB
growth for t from NYC trip growth at t -- then compare to the actual print.

No look-ahead: the seasonal adjustment AND the NYC->reported regression are
re-estimated on the training window each step. We score against a no-skill
baseline (predict the training-mean growth), because a high OOS correlation only
matters if it also beats "assume average growth".
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import config

from .analysis import nyc_quarterly
from .nowcast import _reported_series

_MIN_TRAIN = 9  # quarters before the first nowcast (need trend + 3 dummies + slope)


def _deseason_growth(s: pd.Series, train_n: int) -> pd.Series:
    """Deseasonalized QoQ log-growth, seasonal factors fit on train only."""
    y = np.log(s.to_numpy())
    q = np.array([int(p[-1]) for p in s.index])
    dummies = np.column_stack([(q == k).astype(float) for k in (2, 3, 4)])
    x = np.column_stack([np.ones(train_n), np.arange(train_n), dummies[:train_n]])
    beta, *_ = np.linalg.lstsq(x, y[:train_n], rcond=None)
    deseason = y - dummies @ beta[2:]  # remove train-estimated quarter effect
    return pd.Series(np.diff(deseason), index=s.index[1:])


def oos_predictions(metric: str = "mobility_gross_bookings") -> pd.DataFrame:
    """Point-in-time OOS nowcasts: one row per test quarter (no look-ahead)."""
    nyc = nyc_quarterly()["UBER_trips"]
    rep = _reported_series("UBER", metric)
    common = nyc.index.intersection(rep.index)
    nyc, rep = nyc.loc[common], rep.loc[common]
    n = len(common)

    recs = []
    for t in range(_MIN_TRAIN, n):
        # Train on quarters [0, t); nowcast quarter t.
        gn = _deseason_growth(nyc.iloc[: t + 1], t)
        gr = _deseason_growth(rep.iloc[: t + 1], t)
        train = pd.DataFrame({"nyc": gn, "rep": gr}).iloc[: t - 1].dropna()
        if len(train) < 6 or train["nyc"].std() == 0:
            continue
        b, a = np.polyfit(train["nyc"], train["rep"], 1)  # rep ~ a + b*nyc
        recs.append(
            {
                "period": common[t],
                "pred": a + b * gn.iloc[t - 1],  # growth into quarter t (known now)
                "actual": gr.iloc[t - 1],  # actual reported growth for t
                "baseline": train["rep"].mean(),
            }
        )
    return pd.DataFrame(recs).set_index("period")


def walk_forward(metric: str = "mobility_gross_bookings") -> dict:
    df = oos_predictions(metric)
    preds, actuals = df["pred"].to_numpy(), df["actual"].to_numpy()
    baselines = df["baseline"].to_numpy()
    periods = list(df.index)
    oos_r = float(np.corrcoef(preds, actuals)[0, 1])
    rmse_model = float(np.sqrt(np.mean((actuals - preds) ** 2)))
    rmse_base = float(np.sqrt(np.mean((actuals - baselines) ** 2)))
    hit = float(np.mean(np.sign(preds) == np.sign(actuals)))
    return {
        "metric": metric,
        "n_test": len(preds),
        "test_span": [periods[0], periods[-1]] if periods else None,
        "oos_r": oos_r,
        "rmse_model": rmse_model,
        "rmse_baseline": rmse_base,
        "rmse_improvement": 1 - rmse_model / rmse_base,
        "direction_hit_rate": hit,
    }


def _report(r: dict) -> None:
    print(f"UBER {r['metric']} — walk-forward (expanding window, no look-ahead)")
    print("-" * 60)
    print(f"  test quarters : {r['n_test']}  ({r['test_span'][0]}..{r['test_span'][1]})")
    print(f"  OOS corr(pred, actual) : {r['oos_r']:+.2f}")
    print(
        f"  RMSE model / baseline  : {r['rmse_model']:.3f} / {r['rmse_baseline']:.3f}"
        f"  ({r['rmse_improvement']:+.0%} vs no-skill)"
    )
    print(f"  direction hit rate     : {r['direction_hit_rate']:.0%}")
    verdict = (
        "holds out-of-sample"
        if r["oos_r"] > 0.3 and r["rmse_improvement"] > 0
        else "does NOT hold out-of-sample"
    )
    print(f"  -> {verdict}")


if __name__ == "__main__":
    import json

    res = walk_forward()
    _report(res)
    out = config.OUTPUT_DIR / "walkforward.json"
    out.write_text(json.dumps(res, indent=2))
    print(f"\nWrote {out}")
