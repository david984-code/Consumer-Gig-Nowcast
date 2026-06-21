"""Turn NYC TLC monthly trips into the quarterly signal we bridge to KPIs.

The leading-indicator thesis: NYC dispatched-trip growth (real, reported monthly
by the TLC) tracks Uber/Lyft *global* Mobility-trip growth, and lands ~6 weeks
before the company prints. This module builds the quarterly NYC series and YoY
growth so it can be merged against the reported KPI actuals in
``data/kpi_ground_truth.csv``.
"""

from __future__ import annotations

import pandas as pd

import config

from .data import nyc_tlc


def nyc_quarterly(force: bool = False) -> pd.DataFrame:
    """Calendar-quarter NYC trips per company, with QoQ and YoY growth.

    Only quarters with all three months present are kept, so a partial current
    quarter never masquerades as a full one.
    """
    monthly = nyc_tlc.fetch(force=force)

    quarter = pd.DatetimeIndex(monthly.index).to_period("Q")
    counts = monthly.notna().groupby(quarter).sum()
    qsum = monthly.groupby(quarter).sum(min_count=1)
    complete = (counts == 3).all(axis=1)
    qsum = qsum[complete]

    out = qsum.copy()
    out.columns = [f"{c}_trips" for c in out.columns]
    for co in monthly.columns:
        out[f"{co}_yoy"] = qsum[co].pct_change(4)
    if {"UBER", "LYFT"}.issubset(monthly.columns):
        out["uber_lyft_ratio"] = qsum["UBER"] / qsum["LYFT"]

    out.index = out.index.astype(str)  # "2026Q1" style labels
    out.index.name = "period"
    return out


# NYC rideshare maps to: Uber *Mobility* (here proxied by total Trips, which
# also include Eats -> imperfect) and Lyft Rides (pure rideshare -> clean).
_BRIDGE = {"UBER": ("UBER", "total_trips"), "LYFT": ("LYFT", "rides")}


def kpi_yoy() -> pd.DataFrame:
    """Reported-KPI YoY growth per period, from data/kpi_ground_truth.csv."""
    kpi = pd.read_csv(config.DATA_DIR / "kpi_ground_truth.csv")
    kpi = kpi[kpi["verified"]]
    out = {}
    for nyc_co, (ticker, metric) in _BRIDGE.items():
        s = (
            kpi[(kpi["ticker"] == ticker) & (kpi["metric"] == metric)]
            .set_index("period")["value"]
            .sort_index()
        )
        out[f"{nyc_co}_reported_yoy"] = s.pct_change(4)
    return pd.DataFrame(out)


def bridge(force: bool = False) -> pd.DataFrame:
    """Join NYC trip YoY to reported-KPI YoY and report the relationship."""
    nyc = nyc_quarterly(force=force)
    rep = kpi_yoy()
    cols = {f"{co}_yoy": f"{co}_nyc_yoy" for co in _BRIDGE}
    merged = nyc[list(cols)].rename(columns=cols).join(rep, how="inner").dropna(how="all")

    print("\nNYC -> reported KPI bridge (YoY growth)")
    print("-" * 60)
    for co in _BRIDGE:
        pair = merged[[f"{co}_nyc_yoy", f"{co}_reported_yoy"]].dropna()
        if len(pair) >= 3:
            r = pair.iloc[:, 0].corr(pair.iloc[:, 1])
            print(f"  {co}: corr(NYC, reported) = {r:+.2f}  (n={len(pair)} quarters)")
        else:
            print(f"  {co}: n={len(pair)} — need more reported history to score")

    show = merged.copy()
    for c in show.columns:
        show[c] = show[c].map(lambda v: f"{v:+.1%}" if pd.notna(v) else "-")
    print("\n" + show.to_string())
    out_path = config.OUTPUT_DIR / "bridge.csv"
    merged.to_csv(out_path)
    print(f"\nWrote {out_path}")
    return merged


def _sanity_checks(q: pd.DataFrame) -> None:
    """Print a couple of falsifiable checks so we trust the series."""
    print("\nSanity checks")
    print("-" * 52)
    # 1) COVID: 2020Q2 should be the trough of the whole series.
    if "UBER_trips" in q and "2020Q2" in q.index:
        trough = q["UBER_trips"].idxmin()
        print(f"  Uber trip trough quarter: {trough}  (expect 2020Q2)")
    # 2) Uber should out-dispatch Lyft in NYC every quarter (ratio > 1).
    if "uber_lyft_ratio" in q:
        r = q["uber_lyft_ratio"].dropna()
        print(f"  Uber/Lyft ratio range: {r.min():.2f}-{r.max():.2f}  (expect >1)")


def build(force: bool = False) -> pd.DataFrame:
    q = nyc_quarterly(force=force)
    out_path = config.OUTPUT_DIR / "nyc_quarterly.csv"
    q.to_csv(out_path)
    print(f"Wrote {out_path}  ({len(q)} complete quarters)")
    return q


if __name__ == "__main__":
    q = build(force=False)
    cols = ["UBER_trips", "UBER_yoy", "LYFT_trips", "LYFT_yoy", "uber_lyft_ratio"]
    show = q[[c for c in cols if c in q.columns]].tail(8)
    fmt = show.copy()
    for c in fmt.columns:
        if c.endswith("_yoy"):
            fmt[c] = fmt[c].map(lambda v: f"{v:+.1%}" if pd.notna(v) else "-")
        elif c.endswith("_ratio"):
            fmt[c] = fmt[c].map(lambda v: f"{v:.2f}" if pd.notna(v) else "-")
        else:
            fmt[c] = fmt[c].map(lambda v: f"{v:,.0f}" if pd.notna(v) else "-")
    print(fmt.to_string())
    _sanity_checks(q)
    bridge(force=False)
