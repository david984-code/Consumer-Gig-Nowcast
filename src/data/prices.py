"""Daily adjusted-close prices for the overlay study (UBER, SPY)."""

from __future__ import annotations

import pandas as pd

import config

from . import cache
from .net import flaky_retry

_NAME = "prices"
_TICKERS = ["UBER", "SPY"]


@flaky_retry
def _download(tickers: list[str]) -> pd.DataFrame:
    import yfinance as yf

    raw = yf.download(tickers, start=config.START_DATE, progress=False, auto_adjust=True)
    close = raw["Close"][tickers]
    close.index = pd.to_datetime(close.index)
    close.index.name = "date"
    return close.dropna(how="all")


def fetch(force: bool = False) -> pd.DataFrame:
    """Daily adjusted close for UBER and SPY since config.START_DATE."""
    if not force and cache.is_fresh(_NAME):
        return cache.load(_NAME)
    close = _download(_TICKERS)
    cache.save(_NAME, close)
    return close


if __name__ == "__main__":
    df = fetch(force=True)
    print(f"prices: {df.index.min().date()} -> {df.index.max().date()}, {len(df)} days")
    print(df.tail())
