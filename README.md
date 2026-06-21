# Consumer Gig-Economy Nowcast (UBER · LYFT · DASH)

[![CI](https://github.com/david984-code/Consumer-Gig-Nowcast/actions/workflows/ci.yml/badge.svg)](https://github.com/david984-code/Consumer-Gig-Nowcast/actions/workflows/ci.yml)

A research project building a sector specialist's edge on the gig-economy names:
nowcast the KPIs the Street models from **free, out-of-the-box alt-data**, and
hold a defensible view on whether the next print confirms the thesis.

## The differentiated signal: NYC TLC trip counts

The NYC Taxi & Limousine Commission requires every for-hire base to report trips
monthly. Uber and Lyft each dispatch through their own bases, so we recover
**actual monthly trip counts** for the largest US rideshare market — real ground
truth, not a Google-Trends proxy — going back to 2015, ~6 weeks before earnings.

Latest pull (NYC, monthly dispatched trips):

| Quarter | Uber | Lyft | Uber YoY | Lyft YoY |
|---|---|---|---|---|
| 2025Q3 | 41.7M | 16.6M | −3.0% | +14.9% |
| 2025Q4 | 46.4M | 17.9M | +0.3% | +20.2% |
| 2026Q1 | 45.3M | 17.5M | +2.1% | +9.7% |

### The nowcast test — does NYC trip growth lead the national KPI?

Reported KPIs are pulled verified from SEC filings (`src/data/kpi_edgar.py`). The
test (`src/nowcast.py`) correlates **deseasonalized QoQ growth** (the honest,
roughly-stationary read) — not levels-of-YoY, which is co-trend inflated — with
inference by paired 2-quarter (≈6-month) block bootstrap, plus an **ex-COVID**
robustness cut that drops the 2020 common shock.

Headline is the **contemporaneous (lag-0) nowcast** — predict this quarter's
print; we report the ±1-quarter lags for transparency but do not pick the best
(that would inflate a marginal signal on a short sample).

| Bridge (deseasonalized QoQ growth, lag 0) | r | 95% CI | n | verdict |
|---|---|---|---|---|
| NYC Uber → **total** Trips, full | +0.97 | [+0.84, +0.99] | 28 | COVID artifact |
| NYC Uber → **total** Trips, **ex-COVID** | +0.00 | [−0.24, +0.50] | 20 | no signal |
| NYC Uber → **Mobility GB**, full | +0.99 | [+0.94, +1.00] | 27 | signal |
| **NYC Uber → Mobility GB, ex-COVID** | **+0.85** | **[+0.76, +0.91]** | 20 | **signal ✓** |
| NYC Lyft → Rides | −0.04 | [−0.50, +0.51] | 16 | no signal |
| Trends "DoorDash" → DASH Total Orders | +0.36 | [−0.03, +0.61] | 20 | no signal |
| Trends "DoorDash" → DASH Marketplace GOV | +0.45 | [+0.12, +0.68] | 20 | weak signal |

**The finding:** total Trips fail ex-COVID (r=−0.18) because they're diluted by
Uber **Eats**, which NYC rideshare data can't see. Bridge instead to **Mobility
Gross Bookings** — the rideshare-only metric — and the signal is strong and
COVID-robust: **r=+0.85 ex-COVID, tight CI [+0.76, +0.91], p<0.001, n=20.**
Correlation is concentrated at **lag 0** (−0.01 and +0.01 at ±1 quarter), the
signature of a genuine contemporaneous link — and NYC's quarter closes ~6 weeks
before Uber prints, so lag-0 is a true pre-earnings nowcast.

**Out-of-sample confirmation (`src/walkforward.py`).** A rolling-origin,
expanding-window test — deseasonalization *and* the NYC→reported regression
re-fit on the training window each step, nowcasting each quarter's print from NYC
data known ~6 weeks earlier — holds up over **19 OOS quarters (2021Q3–2026Q1)**:

| OOS metric | result |
|---|---|
| corr(predicted, actual) | **+0.98** |
| RMSE vs no-skill baseline | **−75%** (0.047 vs 0.191) |
| direction hit rate | **95%** (18/19) |

**Verdict: NYC dispatched-trip growth is a defensible, out-of-sample-validated
nowcast of Uber Mobility gross-bookings growth (in-sample ex-COVID r≈0.85; OOS
r≈0.98, 75% error reduction).** This subsector reader earns a position-sizing
sleeve for the UBER Mobility leg of the L/S book.

**The asymmetry — LYFT does NOT work.** With Lyft history now extended to 15
quarters (2022Q1+, via a legacy trend-table parser), NYC Lyft trips do *not*
track Lyft national Rides: r=−0.22, CI [−0.64, +0.33]. (The earlier r=+0.72 at
n=8 was a small-sample fluke — caught by the bootstrap CI.) Lyft's national rides
grow steadily while its NYC trips swing on local share/promo dynamics, so the one
city is pure noise against the national line. **NYC is an Uber-Mobility tool, not
a Lyft tool** — the L/S short/hedge leg needs a different Lyft signal.

**DASH (the natural short leg) — KPI target built, signal still weak.** DoorDash
has no municipal volume dataset, so we test the only free proxy, Google Trends
"DoorDash" search interest, against reported Total Orders / Marketplace GOV
(2021Q1–2026Q1, 21 quarters verified from EDGAR). Contemporaneous result is weak:
GOV r=+0.45 (CI [+0.12, +0.68], just clears zero), Orders r=+0.36 (CI spans
zero). A search proxy is *not* a reliable nowcast — nothing like UBER's
ground-truth trip counts. (There's a suggestive 1-quarter *lead* at r≈0.5–0.6,
but it's lag-selected on n=20 and not claimed.) **The long-UBER / short-DASH pair
has one defended leg (UBER) and one undefended (DASH) — DASH needs a better
signal: app-store rank, web traffic, or card-panel spend.**

> Caveat: NYC trips are *volume*; Mobility GB is *dollars* (volume × price), so
> the bridge predicts the reported $ metric, conflating volume and price. That's
> fine for nowcasting the printed KPI, but it is not a pure volume read.

> **NYC data also gives a competitive/share read:** Lyft has out-grown Uber in
> NYC four quarters running; the Uber/Lyft trip ratio compressed ~3.1x → ~2.6x.

### Appendix — does trading the signal pay? (risk overlay, NOT alpha)

`src/overlay.py` translates the validated nowcast into a beta-hedged overlay:
when the point-in-time nowcast predicts above-trend Mobility growth, hold
`UBER − β·SPY` for the quarter (β≈1.3), else flat. Honest verdict — **accurate
KPI nowcast ≠ tradeable alpha:**

| | ann. return | Sharpe | max DD |
|---|---|---|---|
| deployed (13/19 q) | +4.7% | 0.15 | −25% |
| total (+ cash drag) | +3.2% | 0.13 | −25% |
| always-long benchmark | +1.9% | 0.06 | −44% |

Total-Sharpe 95% block-bootstrap CI **[−0.77, +0.86]**; permutation test vs
random same-on-rate signals **p=0.39**. So the overlay is *not* statistically
established at n=19. Why: NYC's full-quarter data publishes ~coincident with the
print (so the market has already priced the strength), and the signal predicts
growth *level*, not growth-vs-consensus. The one honest positive — it roughly
halved max drawdown (−25% vs −44%) — is suggestive of risk-management value but
indistinguishable from luck at this sample.

**Implication for the L/S book:** the UBER Mobility nowcast is a **conviction /
positioning input** for the discretionary view (you know the print before it
lands), not a standalone systematic alpha sleeve — exactly the framework's
intended role.

## Layout (mirrors the hospitality dashboard)

```
config.py                # paths, cache TTL, company -> TLC base mapping
src/data/nyc_tlc.py      # NYC TLC FHV aggregate -> monthly trips by company
src/data/kpi_edgar.py    # reported KPIs auto-discovered + verified from SEC EDGAR
src/data/prices.py       # UBER/SPY daily close (yfinance) for the overlay
src/data/trends.py       # Google Trends search interest (DASH demand proxy)
src/data/cache.py        # CSV freshness cache
src/data/net.py          # retry/backoff policy
src/analysis.py          # monthly -> quarterly, YoY, sanity checks
src/nowcast.py           # deseasonalized-growth bridge test + block bootstrap
src/walkforward.py       # rolling-origin OOS validation (no look-ahead)
src/overlay.py           # APPENDIX: beta-hedged risk-overlay study
data/kpi_ground_truth.csv  # verified reported KPIs (the prediction target)
outputs/                   # generated: nowcast_results, walkforward, overlay, ...
```

## Run

Managed with **uv** (`pyproject.toml` + `uv.lock`, pinned to Python 3.11):

```bash
uv sync                          # create env from the lockfile
uv run python -m src.data.kpi_edgar   # build verified KPI ground truth (EDGAR)
uv run python -m src.nowcast          # bridge tests + block-bootstrap CIs
uv run python -m src.walkforward      # OOS validation of the UBER signal
uv run python -m src.overlay          # risk-overlay appendix
uv run pytest                         # tests; ruff/mypy are the rest of the gate
```

> **OneDrive note:** this repo lives under OneDrive, which can't hardlink. If `uv`
> errors on venv creation, set `UV_LINK_MODE=copy` (or put the venv outside
> OneDrive). A pip fallback also works: `pip install -r requirements.txt`.

## Roadmap

1. ✅ NYC TLC fetcher + quarterly signal (validated: 2020Q2 COVID trough,
      Uber>Lyft always)
2. ✅ Verified reported KPIs auto-discovered from SEC EDGAR (`kpi_edgar.py`):
      UBER 2019Q1–2026Q1, LYFT 2023Q4–2026Q1, every value cross-checked via the
      year-ago overlap; unverified rows dropped and reported.
3. ✅ Proper nowcast test (`nowcast.py`): deseasonalized growth + block-bootstrap
      CI + ex-COVID robustness. Total Trips fail ex-COVID (Eats dilution).
4. ✅ **Better target — SIGNAL FOUND.** NYC Uber → Mobility Gross Bookings:
      **r=+0.85 ex-COVID, CI [+0.76,+0.91], lag 0, n=20.** Defensible pre-earnings
      nowcast for UBER Mobility. This reader earns an L/S sleeve for the UBER leg.
5. ✅ Parse LYFT's legacy trend-table format (`kpi_edgar._extract_legacy` +
      cross-release triangulation) → Lyft history to 2022Q1 (n=15). **Re-tested:
      LYFT bridge is null (r=−0.22, CI spans 0).** NYC works for Uber, not Lyft.
6. ✅ Walk-forward OOS check (`walkforward.py`): rolling-origin, no look-ahead —
      19 quarters, OOS r=+0.98, −75% RMSE vs no-skill, 95% direction hits. Holds.
7. ✅ DASH KPI target (Total Orders, Marketplace GOV, 2021Q1+, EDGAR) + first
      free signal (Google Trends). **Weak: GOV r=+0.45, Orders not significant.**
      Search proxy insufficient → DASH leg still undefended.
8. ⬜ A **better DASH signal** (app-store rank, web traffic, card-panel) and a
      **different LYFT signal** (NYC is out) to defend the short/hedge legs.
9. ⬜ **Multi-city aggregate** — add Chicago TNP to sharpen UBER / retry LYFT.
10. ✅ Risk-overlay appendix (`overlay.py`): beta-hedged, permutation control +
      bootstrap CI. **Not statistically established (Sharpe CI [−0.77,+0.86],
      p=0.39, n=19)** — KPI nowcast ≠ alpha; it's a conviction/positioning input,
      not a systematic sleeve. Halved max DD (suggestive, not significant).
11. ⬜ Feed the validated nowcast to the L/S layer as a conviction input (not a
      sizing knob); wire UBER Mobility nowcast onto the dashboard alongside the
      lodging reader.

## Data sources (all free)

- NYC TLC FHV Base Aggregate Report — `data.cityofnewyork.us` dataset `2v9c-2k7f`
- (planned) Chicago TNP Trips, TSA throughput, Open-Meteo, Google Trends

## Part of a series

A free-data **consumer subsector reader** built to a consistent honest-numbers bar
(validated signals + openly-reported nulls + a ruff/mypy/pytest CI gate):

- **Gig (this repo)** — NYC TLC trips → Uber Mobility GB growth (OOS r≈0.98).
- [Airlines-Alt-Data-Nowcast](https://github.com/david984-code/Airlines-Alt-Data-Nowcast)
  — TSA throughput → carrier RPM growth (domestic carriers OOS r≈0.93–0.97).
- [Hospitality-Alt-Data-Dashboard](https://github.com/david984-code/hospitality-alt-data-dashboard)
  — TSA / BLS / Trends → hotel-franchisor demand (MAR/HLT/H).
- [Macau-Gaming-Nowcast](https://github.com/david984-code/Macau-Gaming-Nowcast)
  — Macau GGR → casino operator revenue.
- **→ [Consumer-LS-Book](https://github.com/david984-code/Consumer-LS-Book)** — the
  market-neutral long/short book these readers feed (demand + valuation sizing,
  concentration caps, beta hedge, honest walk-forward test).

Recurring finding across both: free alt-data excels at *nowcasting the print* as a
conviction input, while systematic tradeable pairs keep coming up empty — reported
honestly rather than dressed up.
