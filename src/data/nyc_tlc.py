"""NYC TLC FHV Base Aggregate Report -> monthly Uber/Lyft dispatched trips.

The NYC Taxi & Limousine Commission requires every for-hire base to report
trips monthly. Uber and Lyft each dispatch through their own bases, tagged in
``base_name``, so we can recover *actual* monthly trip counts for the largest
US rideshare market -- real ground truth, not a search-interest proxy.

Dataset 2v9c-2k7f "FHV Base Aggregate Report" carries a consistent monthly
schema back to Jan 2015, so it covers the whole HVFHV era on its own. (The
separate "- Historical" set, 2bmr-jdsv, is the older *weekly* report with a
different schema; not needed here.)

We push the aggregation server-side (SUM ... GROUP BY year, month) so we pull a
few hundred rows instead of the full base-level table.

Source: https://data.cityofnewyork.us/Transportation/FHV-Base-Aggregate-Report/2v9c-2k7f
"""

from __future__ import annotations

import pandas as pd
import requests

import config

from . import cache
from .net import network_retry

_DATASET = "https://data.cityofnewyork.us/resource/2v9c-2k7f.json"
_NAME = "nyc_tlc_trips"
_HEADERS = {"User-Agent": "Mozilla/5.0 (research; gig-economy nowcast)"}


def _company_clause() -> str:
    """SoQL predicate matching any covered company's base names."""
    likes = []
    for patterns in config.TLC_COMPANY_BASES.values():
        likes += [f"upper(base_name) like '%{p}%'" for p in patterns]
    return "(" + " OR ".join(likes) + ")"


def _label(base_name: str) -> str | None:
    """Map a TLC base_name to a covered company ticker, else None."""
    up = base_name.upper()
    for company, patterns in config.TLC_COMPANY_BASES.items():
        if any(p in up for p in patterns):
            return company
    return None


@network_retry
def _fetch_dataset() -> pd.DataFrame:
    """Grouped pull from the Socrata dataset: company x month trip sums."""
    params: dict[str, str | int] = {
        "$select": (
            "base_name,year,month,"
            "sum(total_dispatched_trips) as trips,"
            "sum(total_dispatched_shared_trips) as shared_trips,"
            "sum(unique_dispatched_vehicles) as vehicles"
        ),
        "$where": _company_clause(),
        "$group": "base_name,year,month",
        "$limit": 50000,
    }
    if config.SOCRATA_APP_TOKEN:
        params["$$app_token"] = config.SOCRATA_APP_TOKEN
    r = requests.get(_DATASET, params=params, headers=_HEADERS, timeout=60)
    r.raise_for_status()
    rows = r.json()
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def fetch(force: bool = False) -> pd.DataFrame:
    """Return monthly dispatched trips by company.

    Index: month-end Timestamp. Columns: one per company (e.g. UBER, LYFT)
    holding total dispatched trips that month.
    """
    if not force and cache.is_fresh(_NAME):
        return cache.load(_NAME)

    raw = _fetch_dataset()
    raw["company"] = raw["base_name"].map(_label)
    raw = raw.dropna(subset=["company"])
    for col in ("year", "month", "trips", "shared_trips", "vehicles"):
        raw[col] = pd.to_numeric(raw[col], errors="coerce")

    # Collapse duplicate (company, month) rows that span both datasets.
    raw["date"] = pd.to_datetime(
        dict(year=raw["year"], month=raw["month"], day=1)
    ) + pd.offsets.MonthEnd(0)
    monthly = raw.groupby(["date", "company"])["trips"].sum().unstack("company").sort_index()
    monthly = monthly[monthly.index >= config.START_DATE]
    monthly.index.name = "date"

    cache.save(_NAME, monthly)
    return monthly


if __name__ == "__main__":
    df = fetch(force=True)
    print(f"NYC TLC monthly trips: {df.index.min().date()} -> {df.index.max().date()}")
    print(f"companies: {list(df.columns)}\n")
    print(df.tail(6).map(lambda v: f"{v:,.0f}" if pd.notna(v) else "-"))
