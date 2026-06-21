"""Reported KPIs straight from SEC EDGAR earnings press releases (primary source).

These are the prediction targets in ``data/kpi_ground_truth.csv``. We parse the
operating/financial highlights tables in each quarter's 8-K Exhibit 99.1.

Integrity model: each release reports the current quarter *and* the year-ago
quarter. We extract both, then cross-check that the year-ago value in release N
equals the current value independently parsed from release N-4. A metric is only
written with ``verified=TRUE`` when that check passes (or there is no overlap to
contradict it). SEC requires a declared User-Agent with contact info.
"""

from __future__ import annotations

import json
import math
import os
import re
from io import StringIO

import pandas as pd
import requests

import config

from .net import network_retry

# SEC asks for a declared User-Agent with contact info; set SEC_UA in your .env.
_UA = {"User-Agent": os.environ.get("SEC_UA", "consumer-gig-nowcast research (set SEC_UA)")}
_A = "https://www.sec.gov/Archives/edgar/data"
_SUB = "https://data.sec.gov/submissions"
_CIK = {"UBER": 1543151, "LYFT": 1759509, "DASH": 1792789}
_RELEASE_CACHE = "edgar_releases.json"  # under config.DATA_DIR

# Filing month -> (fiscal quarter, year offset). These two report on a fixed
# calendar: Q4/FY in Jan-Feb, Q1 in Apr-May, Q2 in Jul-Aug, Q3 in Oct-Nov.
_MONTH_TO_Q = {
    1: ("Q4", -1),
    2: ("Q4", -1),
    3: ("Q4", -1),
    4: ("Q1", 0),
    5: ("Q1", 0),
    6: ("Q1", 0),
    7: ("Q2", 0),
    8: ("Q2", 0),
    9: ("Q2", 0),
    10: ("Q3", 0),
    11: ("Q3", 0),
    12: ("Q3", 0),
}


@network_retry
def _get(url: str) -> requests.Response:
    r = requests.get(url, headers=_UA, timeout=30)
    r.raise_for_status()
    return r


def _earnings_8ks(cik: int) -> list[tuple[str, str, str]]:
    """All earnings 8-Ks (item 2.02) as (filing_date, accession, cover_doc)."""
    j = _get(f"{_SUB}/CIK{cik:010d}.json").json()
    blocks = [j["filings"]["recent"]]
    for f in j["filings"].get("files", []):
        blocks.append(_get(f"{_SUB}/{f['name']}").json())
    out = []
    for b in blocks:
        for form, date, items, acc, doc in zip(
            b["form"],
            b["filingDate"],
            b["items"],
            b["accessionNumber"],
            b["primaryDocument"],
            strict=True,
        ):
            if form == "8-K" and "2.02" in items:
                out.append((date, acc.replace("-", ""), doc))
    return out


def _period_from_date(filing_date: str) -> str:
    y, m = int(filing_date[:4]), int(filing_date[5:7])
    q, off = _MONTH_TO_Q[m]
    return f"{y + off}{q}"


def _press_release_url(cik: int, acc: str, cover_doc: str) -> str | None:
    """The press-release exhibit = largest .htm that isn't the cover, XBRL, or deck.

    The 8-K cover is excluded via ``cover_doc``; we also skip wrapper docs
    ("form8...") and slide decks ("presentation"). We must NOT skip on a bare "8k"
    substring -- real press releases can be named like "a8kerexhibit991...".
    """
    idx = _get(f"{_A}/{cik}/{acc}/index.json").json()["directory"]["item"]
    best, best_size = None, -1
    for it in idx:
        name = it["name"]
        low = name.lower()
        if not low.endswith(".htm") or low.startswith("r") or name == cover_doc:
            continue
        if "form8" in low or "presentation" in low:
            continue
        size = int(it.get("size", 0))
        if size > best_size:
            best, best_size = name, size
    return f"{_A}/{cik}/{acc}/{best}" if best else None


def discover(company: str, refresh: bool = False) -> dict[str, str]:
    """Map period -> press-release URL for a company, cached to data/."""
    cache_path = config.DATA_DIR / _RELEASE_CACHE
    cached = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    if not refresh and company in cached:
        return cached[company]

    cik = _CIK[company]
    releases: dict[str, str] = {}
    for date, acc, doc in _earnings_8ks(cik):
        period = _period_from_date(date)
        if period in releases:  # keep the earliest-filed (original) release
            continue
        url = _press_release_url(cik, acc, doc)
        if url:
            releases[period] = url

    cached[company] = dict(sorted(releases.items()))
    cache_path.write_text(json.dumps(cached, indent=2))
    return cached[company]


# Legacy hand-verified URLs, kept as a reference for recent quarters.
UBER_RELEASES = {
    "2024Q1": f"{_A}/1543151/000154315124000017/uberq124earningspressrelea.htm",
    "2024Q2": f"{_A}/1543151/000154315124000024/uberq224earningspressrelea.htm",
    "2024Q3": f"{_A}/1543151/000154315124000033/uberq324earningspressrelea.htm",
    "2024Q4": f"{_A}/1543151/000154315125000004/uberq424earningspressrelea.htm",
    "2025Q1": f"{_A}/1543151/000154315125000012/uberq125earningspressrelea.htm",
    "2025Q2": f"{_A}/1543151/000154315125000020/uberq225earningspressrelea.htm",
    "2025Q3": f"{_A}/1543151/000154315125000030/uberq325earningspressrelea.htm",
    "2025Q4": f"{_A}/1543151/000154315126000011/uberq425earningspressrelea.htm",
    "2026Q1": f"{_A}/1543151/000154315126000019/uberq126earningspressrelea.htm",
}
LYFT_RELEASES = {
    "2024Q1": f"{_A}/1759509/000175950924000064/lyft-20240331xpressrelease.htm",
    "2024Q2": f"{_A}/1759509/000175950924000096/lyft-20240630xpressrelease.htm",
    "2024Q3": f"{_A}/1759509/000175950924000121/lyft-20240930xpressrelease.htm",
    "2024Q4": f"{_A}/1759509/000175950925000009/lyft-2024x12x31pressreleas.htm",
    "2025Q1": f"{_A}/1759509/000175950925000084/lyft-20250331xpressrelease.htm",
    "2025Q2": f"{_A}/1759509/000175950925000123/lyft-20250630xpressrelease.htm",
    "2025Q3": f"{_A}/1759509/000162828025049556/lyft-20250930xpressrelease.htm",
    "2025Q4": f"{_A}/1759509/000162828026006817/lyft-2025x12x31pressreleas.htm",
    "2026Q1": f"{_A}/1759509/000162828026032102/lyft-20260331xpressrelease.htm",
}

# Exact (case-insensitive) label -> canonical metric name. Exact match avoids
# grabbing segment sub-lines (e.g. "Mobility" rows) by accident.
UBER_METRICS = {
    "trips": "total_trips",
    "monthly active platform consumers (“mapcs”)": "monthly_active_platform_consumers",
    # First "Mobility" row in the highlights = Mobility Gross Bookings (the
    # Gross Bookings section precedes Revenue/EBITDA), isolating rideshare $.
    "mobility": "mobility_gross_bookings",
}
LYFT_METRICS = {
    "rides": "rides",
    "active riders": "active_riders",
}

# Column layout of each company's operating-metrics rows, confirmed from the
# filings, as indices into the row's ordered-distinct numeric values:
#   Uber prints [year-ago, current]                       -> current=1, ya=0
#   Lyft prints [current, sequential-prior-qtr, year-ago] -> current=0, ya=2
COLMAP = {
    "UBER": {"current": 1, "year_ago": 0},
    "LYFT": {"current": 0, "year_ago": 2},
}


def _num(tok: str) -> float | None:
    tok = tok.replace(",", "").replace("$", "").strip()
    neg = tok.startswith("(") and tok.endswith(")")
    tok = tok.strip("()%")
    try:
        v = float(tok)
    except ValueError:
        return None
    if not math.isfinite(v):  # reject 'nan'/'inf' strings that float() accepts
        return None
    return -v if neg else v


def _ordered_distinct(vals: list[float]) -> list[float]:
    out: list[float] = []
    for v in vals:
        if not out or out[-1] != v:
            out.append(v)
    return out


def _extract(url: str, metrics: dict[str, str]) -> dict[str, list[float]]:
    """Return {metric: [col0, col1, ...]} of ordered-distinct values per row.

    Cells are duplicated by HTML colspans, so we collapse consecutive repeats;
    the remaining sequence is the printed left-to-right column order. ``fetch``
    indexes into it per company via ``COLMAP``.
    """
    r = _get(url)
    found: dict[str, list[float]] = {}
    for tbl in pd.read_html(StringIO(r.text)):
        tbl = tbl.dropna(axis=1, how="all").dropna(axis=0, how="all")
        for _, row in tbl.iterrows():
            cells = [str(c) for c in row.values if str(c) != "nan"]
            if not cells:
                continue
            label = re.sub(r"\s+", " ", cells[0]).strip().lower()
            metric = metrics.get(label)
            if not metric or metric in found:
                continue
            nums = [v for c in cells[1:] if (v := _num(c)) is not None]
            distinct = _ordered_distinct([v for v in nums if abs(v) >= 1])
            if len(distinct) >= 2:
                found[metric] = distinct
    return found


# Lyft's pre-2023Q4 releases used a wide multi-period TREND table instead of the
# 3-column highlights box: a "year" header row (2021, 2022, ...) over a "period"
# row (Total, Q1..Q4), each value triplicated by colspan. We map every column to
# its (year, quarter) and keep only the quarterly ones.
_LEGACY_LABELS = {"rides": "rides", "active riders": "active_riders"}
_QSET = {"Q1", "Q2", "Q3", "Q4"}


def _legacy_header(rows: list[list]) -> tuple[list[str | None], list[str | None]]:
    """Find the (year, period) header rows of a legacy trend table, by column."""
    ncol = len(rows[0]) if rows else 0
    years: list[str | None] = [None] * ncol
    periods: list[str | None] = [None] * ncol
    for row in rows:
        cells = [re.sub(r"\s+", " ", str(c)).strip() for c in row]
        is_year = [bool(re.fullmatch(r"20\d\d", c.replace(".0", ""))) for c in cells]
        if sum(is_year) >= 2 and not any(years):
            years = [
                c.replace(".0", "") if y else None for c, y in zip(cells, is_year, strict=True)
            ]
        if sum(c in _QSET or c == "Total" for c in cells) >= 2 and not any(periods):
            periods = [c if (c in _QSET or c == "Total") else None for c in cells]
    return years, periods


def _legacy_row(row: list, years: list[str | None], periods: list[str | None]) -> dict:
    pmap: dict[str, float] = {}
    for j, v in enumerate(row):
        if periods[j] in _QSET and years[j] and (val := _num(str(v))) is not None:
            pmap[f"{years[j]}{periods[j]}"] = val
    return pmap


def _extract_legacy(url: str) -> dict[str, dict[str, float]]:
    """Return {metric: {period: value}} from a legacy Lyft trend table."""
    out: dict[str, dict[str, float]] = {}
    for tbl in pd.read_html(StringIO(_get(url).text)):
        flat = " ".join(map(str, tbl.values.flatten()))
        if "Rides" not in flat or "Active Riders" not in flat:
            continue
        rows = [list(tbl.iloc[i]) for i in range(len(tbl))]
        years, periods = _legacy_header(rows)
        if not any(years) or not any(periods):
            continue
        for row in rows:
            label = re.sub(r"\s+", " ", str(row[0])).strip().lower()
            metric = _LEGACY_LABELS.get(label)
            if metric and (pmap := _legacy_row(row, years, periods)):
                out[metric] = pmap
        return out
    return out


def _prior_period(period: str) -> str:
    y, q = int(period[:4]), int(period[-1])
    return f"{y - 1}Q{q}"


# DoorDash prints a trailing 5-quarter TREND table (oldest -> newest, current
# last). We map each column back from the release period and triangulate the
# overlaps across releases, same as Lyft's legacy table.
_DASH_LABELS = {"Total Orders": "total_orders", "Marketplace GOV": "marketplace_gov"}


def _trailing_periods(end_period: str, n: int) -> list[str]:
    """The n quarters ending at end_period, oldest first (e.g. trend columns)."""
    y, q = int(end_period[:4]), int(end_period[-1])
    out = []
    for k in range(n):
        qq, yy = q - (n - 1 - k), y
        while qq < 1:
            qq, yy = qq + 4, yy - 1
        out.append(f"{yy}Q{qq}")
    return out


def _extract_dash(url: str, period: str) -> dict[str, dict[str, float]]:
    r = _get(url)
    out: dict[str, dict[str, float]] = {}
    for tbl in pd.read_html(StringIO(r.text)):
        flat = " ".join(map(str, tbl.values.flatten()))
        if "Total Orders" not in flat or "Marketplace GOV" not in flat:
            continue
        for _, row in tbl.iterrows():
            cells = [re.sub(r"\s+", " ", str(c)).strip() for c in row.values if str(c) != "nan"]
            ded = _ordered_distinct_str(cells)
            metric = _DASH_LABELS.get(ded[0]) if ded else None
            if not metric:
                continue
            nums = [v for c in ded[1:] if (v := _num(c)) is not None and abs(v) >= 50]
            pmap = dict(zip(_trailing_periods(period, len(nums)), nums, strict=True))
            if pmap:
                out[metric] = pmap
        return out
    return out


def _ordered_distinct_str(cells: list[str]) -> list[str]:
    out: list[str] = []
    for c in cells:
        if not out or out[-1] != c:
            out.append(c)
    return out


def _seq_prior(period: str) -> str:
    y, q = int(period[:4]), int(period[-1])
    return f"{y}Q{q - 1}" if q > 1 else f"{y - 1}Q4"


def _close(a: float, b: float) -> bool:
    return abs(a - b) < max(0.1, 0.01 * abs(a))


_Obs = dict[tuple[str, str], list[tuple[float, str]]]


def _push(obs: _Obs, period: str, metric: str, value: float, url: str) -> None:
    obs.setdefault((period, metric), []).append((value, url))


def _dash_observations(releases: dict[str, str]) -> _Obs:
    obs: _Obs = {}
    for period, url in releases.items():
        for metric, pmap in _extract_dash(url, period).items():
            for per, val in pmap.items():
                _push(obs, per, metric, val, url)
    return obs


def _highlights_observations(company: str, releases: dict[str, str]) -> _Obs:
    """Pool current / year-ago / (Lyft) seq-prior / legacy-trend observations."""
    obs: _Obs = {}
    metrics = {"UBER": UBER_METRICS, "LYFT": LYFT_METRICS}[company]
    cur_idx, ya_idx = COLMAP[company]["current"], COLMAP[company]["year_ago"]
    for period, url in releases.items():
        # Highlights box is the format from 2023Q4 on (always, for Uber); running
        # it on Lyft's older trend tables yields garbage -> gate by era.
        if company == "UBER" or period >= "2023Q4":
            for metric, vals in _extract(url, metrics).items():
                if cur_idx < len(vals):
                    _push(obs, period, metric, vals[cur_idx], url)
                if ya_idx < len(vals):
                    _push(obs, _prior_period(period), metric, vals[ya_idx], url)
                if company == "LYFT" and len(vals) >= 3:  # [cur, P-1, year-ago]
                    _push(obs, _seq_prior(period), metric, vals[1], url)
        if company == "LYFT":
            for metric, pmap in _extract_legacy(url).items():
                for per, val in pmap.items():
                    _push(obs, per, metric, val, url)
    return obs


def fetch(company: str) -> pd.DataFrame:
    """Tidy long frame of reported KPIs, verified by cross-release triangulation.

    Pools every release's observations of each quarter (current, year-ago P-4,
    Lyft seq-prior P-1, and legacy/DASH trend-table runs), then ``_triangulate``
    anchors values >=2 releases agree on and trusts the rest of a proven release.
    """
    releases = discover(company)
    obs = (
        _dash_observations(releases)
        if company == "DASH"
        else _highlights_observations(company, releases)
    )
    rows = _triangulate(obs, company)
    return pd.DataFrame(rows).sort_values(["metric", "period"]).reset_index(drop=True)


def _consensus(vals: list[tuple[float, str]]) -> tuple[float, int]:
    """Value backed by the most distinct releases, and that release count."""
    best, best_n = vals[0][0], 0
    for v, _ in vals:
        n = len({u for v2, u in vals if _close(v, v2)})
        if n > best_n:
            best, best_n = v, n
    return best, best_n


def _anchors_and_trusted(obs: _Obs) -> tuple[dict[tuple[str, str], float], set[str]]:
    """Quarters >=2 releases agree on (anchors) and releases that match an anchor."""
    anchor: dict[tuple[str, str], float] = {}
    for key, vals in obs.items():
        val, n = _consensus(vals)
        if n >= 2:
            anchor[key] = val
    trusted = {u for key, val in anchor.items() for v, u in obs[key] if _close(v, val)}
    return anchor, trusted


def _triangulate(obs: _Obs, ticker: str) -> list[dict]:
    """Anchor/trust/verify pooled observations. Pure -> unit-tested directly."""
    anchor, trusted = _anchors_and_trusted(obs)
    rows = []
    for (period, metric), vals in obs.items():
        val, _ = _consensus(vals)
        src = next((u for v, u in vals if _close(v, val)), vals[0][1])
        verified = (period, metric) in anchor or any(
            u in trusted and _close(v, val) for v, u in vals
        )
        rows.append(
            {
                "ticker": ticker,
                "period": period,
                "metric": metric,
                "value": val,
                "source_url": src,
                "verified": verified,
            }
        )
    return rows


_UNITS = {
    "total_trips": "millions",
    "monthly_active_platform_consumers": "millions",
    "mobility_gross_bookings": "usd_millions",
    "rides": "millions",
    "active_riders": "millions",
    "total_orders": "millions",
    "marketplace_gov": "usd_millions",
}


def build() -> pd.DataFrame:
    """Fetch all companies; write only cross-check-verified rows to the CSV.

    Unverified rows (a value no other release corroborates) are dropped from the
    ground truth and reported, never silently included.
    """
    raw = pd.concat([fetch("UBER"), fetch("LYFT"), fetch("DASH")], ignore_index=True)
    dropped = raw[~raw["verified"]]
    if not dropped.empty:
        print("Dropped (failed year-ago cross-check, NOT written):")
        for _, r in dropped.iterrows():
            print(f"  {r['ticker']} {r['period']} {r['metric']} = {r['value']:,.1f}")

    df = raw[raw["verified"]].copy()
    df["unit"] = df["metric"].map(_UNITS)
    df = df[["ticker", "period", "metric", "value", "unit", "source_url", "verified"]]
    out = config.DATA_DIR / "kpi_ground_truth.csv"
    df.to_csv(out, index=False)
    span = df.groupby("ticker")["period"].agg(["min", "max", "count"])
    print(f"\nWrote {out}  ({len(df)} verified rows)")
    print(span.to_string())
    return df


if __name__ == "__main__":
    df = build()
    for co in ("UBER", "LYFT"):
        print(f"\n===== {co} =====")
        sub = df[df["ticker"] == co]
        for metric, g in sub.groupby("metric"):
            bad = (~g["verified"]).sum()
            flag = "OK" if bad == 0 else f"{bad} UNVERIFIED"
            print(f"\n{metric}  [{flag}]")
            for _, r in g.iterrows():
                mark = "" if r["verified"] else "  <-- check"
                print(f"  {r['period']}  {r['value']:>12,.0f}{mark}")
