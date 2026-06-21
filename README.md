# Consumer Gig-Economy Nowcast (UBER · LYFT · DASH)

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

| Bridge (deseasonalized QoQ growth) | r | 95% CI | n | verdict |
|---|---|---|---|---|
| NYC Uber → **total** Trips, full | +0.97 | [+0.84, +0.99] | 28 | COVID artifact |
| NYC Uber → **total** Trips, **ex-COVID** | −0.18 | [−0.49, +0.21] | 19 | no signal |
| NYC Uber → **Mobility GB**, full | +0.98 | [+0.91, +0.99] | 23 | signal |
| **NYC Uber → Mobility GB, ex-COVID** | **+0.85** | **[+0.76, +0.91]** | 20 | **signal ✓** |
| NYC Lyft → Rides, full | +0.56 | [−0.60, +0.98] | 8 | underpowered |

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
data known ~6 weeks earlier — holds up over **15 OOS quarters (2022Q3–2026Q1)**:

| OOS metric | result |
|---|---|
| corr(predicted, actual) | **+0.95** |
| RMSE vs no-skill baseline | **−79%** (0.035 vs 0.162) |
| direction hit rate | **93%** (14/15) |

**Verdict: NYC dispatched-trip growth is a defensible, out-of-sample-validated
nowcast of Uber Mobility gross-bookings growth (in-sample ex-COVID r≈0.85; OOS
r≈0.95, 79% error reduction).** This subsector reader earns a position-sizing
sleeve for the UBER Mobility leg of the L/S book. LYFT is not yet established
(only 10 quarters; CI spans zero) — needs its pre-2023Q4 history.

> Caveat: NYC trips are *volume*; Mobility GB is *dollars* (volume × price), so
> the bridge predicts the reported $ metric, conflating volume and price. That's
> fine for nowcasting the printed KPI, but it is not a pure volume read.

> **NYC data also gives a competitive/share read:** Lyft has out-grown Uber in
> NYC four quarters running; the Uber/Lyft trip ratio compressed ~3.1x → ~2.6x.

## Layout (mirrors the hospitality dashboard)

```
config.py              # paths, cache TTL, company -> TLC base mapping
src/data/nyc_tlc.py    # NYC TLC FHV aggregate -> monthly trips by company
src/data/cache.py      # CSV freshness cache
src/data/net.py        # retry/backoff policy
src/analysis.py        # monthly -> quarterly, YoY, sanity checks, bridge
data/kpi_ground_truth.csv  # reported KPIs (the prediction target)
data/KPI_SOURCES.md        # where each KPI comes from + filling rules
outputs/nyc_quarterly.csv  # generated quarterly signal table
```

## Run

```bash
pip install -r requirements.txt
python -m src.data.nyc_tlc   # fetch + cache NYC monthly trips
python -m src.analysis       # build quarterly signal + sanity checks
```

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
5. ⬜ Parse LYFT's pre-2023Q4 "5-quarter trend" table to extend history (only 10
      quarters now → CI spans zero). Then re-test the LYFT bridge with real n.
6. ✅ Walk-forward OOS check (`walkforward.py`): rolling-origin, no look-ahead —
      15 quarters, OOS r=+0.95, −79% RMSE vs no-skill, 93% direction hits. Holds.
7. ⬜ **Multi-city aggregate** — add Chicago TNP (+ other open-data cities) to see
      if the signal strengthens / generalizes beyond NYC.
8. ⬜ Risk-overlay appendix (gate long on signal sign; deployed/total Sharpe +
      maxDD, bootstrap CIs; framed as risk overlay, not alpha), then feed the
      r≈0.85 signal-quality number to the L/S position-sizing layer.
9. ⬜ Reframe NYC as a **share signal** (Uber vs Lyft) — the secondary read.

## Data sources (all free)

- NYC TLC FHV Base Aggregate Report — `data.cityofnewyork.us` dataset `2v9c-2k7f`
- (planned) Chicago TNP Trips, TSA throughput, Open-Meteo, Google Trends
