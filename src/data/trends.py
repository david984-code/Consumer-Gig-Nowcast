"""Google Trends search interest via pytrends (a free demand proxy for DASH).

Trends is rate-limited and returns *relative* interest (0-100), so we pull each
term once over the full window and cache. Quarterly mean is the signal we bridge
to reported KPIs.
"""

from __future__ import annotations

import pandas as pd
from tenacity import retry, stop_after_attempt, wait_exponential

import config

from . import cache

_NAME = "google_trends"
TERMS = {"DASH": "DoorDash"}


@retry(reraise=True, stop=stop_after_attempt(3),
       wait=wait_exponential(multiplier=5, min=5, max=30))
def _interest(pytrends, term: str, timeframe: str) -> pd.Series:
    pytrends.build_payload([term], timeframe=timeframe, geo="US")
    df = pytrends.interest_over_time()
    if df.empty:
        raise RuntimeError(f"empty Trends response for {term}")
    return df[term]


def fetch(force: bool = False) -> pd.DataFrame:
    """Weekly/monthly search interest, one column per ticker."""
    if not force and cache.is_fresh(_NAME):
        return cache.load(_NAME)

    from pytrends.request import TrendReq

    pytrends = TrendReq(hl="en-US", tz=300)
    timeframe = f"{config.START_DATE} {pd.Timestamp.today():%Y-%m-%d}"
    cols = {}
    for ticker, term in TERMS.items():
        try:
            cols[ticker] = _interest(pytrends, term, timeframe)
        except Exception as exc:  # noqa: BLE001 - keep other terms if one fails
            print(f"[trends] {term} failed after retries: {exc}")
    out = pd.DataFrame(cols)
    out.index = pd.to_datetime(out.index)
    out.index.name = "date"
    if not out.empty:
        cache.save(_NAME, out)
    return out


def quarterly(ticker: str, force: bool = False) -> pd.Series:
    """Search interest as a quarterly mean, indexed 'YYYYQn' to match KPIs."""
    s = fetch(force=force)[ticker].dropna()
    q = s.groupby(pd.DatetimeIndex(s.index).to_period("Q")).mean()
    q.index = q.index.astype(str)
    q.index.name = "period"
    return q


if __name__ == "__main__":
    print(quarterly("DASH", force=True).tail(8))
