"""Runtime configuration for the Consumer Gig-Economy Nowcast.

Module-level constants (no TOML needed for a single-user research project).
Secrets, if any, load from a local .env that is never committed.
"""

from __future__ import annotations

import os
from pathlib import Path

# Optional .env support (only needed once we add keyed sources).
try:
    from dotenv import load_dotenv

    _ENV = Path(__file__).resolve().parent / ".env"
    if _ENV.exists():
        load_dotenv(_ENV)
except ImportError:  # dotenv is optional until a keyed source is added
    pass

ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"
OUTPUT_DIR = ROOT_DIR / "outputs"
DATA_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

# How long a cached CSV is considered fresh before we re-fetch.
CACHE_TTL_HOURS = 24.0

# Earliest month we care about (NYC TLC HVFHV era starts Feb 2019).
START_DATE = "2019-01-01"

# Companies we cover and how each maps to NYC TLC FHV base names.
# The FHV Base Aggregate Report tags Uber and Lyft trips by base_name.
TLC_COMPANY_BASES: dict[str, list[str]] = {
    "UBER": ["UBER"],
    "LYFT": ["LYFT"],
}

# Optional Socrata app token raises rate limits; works fine without one.
SOCRATA_APP_TOKEN = os.environ.get("SOCRATA_APP_TOKEN")
