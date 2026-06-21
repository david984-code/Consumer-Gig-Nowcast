# KPI ground-truth sources

`kpi_ground_truth.csv` is the prediction target — the *actual* numbers each
company reports. Every value must be hand-verified against a primary source and
the `source_url` + `verified=TRUE` set before it's used. No estimates here;
estimates live in the model outputs, not the ground truth.

Long format: one row per (ticker, period, metric). `period` is the fiscal
quarter (e.g. `2025Q4`); `report_date` is when it was actually released (used to
avoid look-ahead in the nowcast backtest).

## Uber (UBER)
Primary source: Uber quarterly **earnings press release** and **shareholder
deck** on the IR site — https://investor.uber.com → Quarterly Earnings.

| metric | definition | where reported |
|---|---|---|
| mobility_gross_bookings | Total $ value of Mobility rides (incl. fares, taxes, fees) | Press release segment table |
| delivery_gross_bookings | Total $ value of Delivery orders | Press release segment table |
| mobility_trips | Mobility trips in the quarter | Shareholder deck / 10-Q |
| total_trips | All trips (Mobility + Delivery) | Press release highlights |
| monthly_active_platform_consumers | MAPCs (avg monthly active consumers) | Press release highlights |
| adjusted_ebitda | Company-defined Adjusted EBITDA | Press release + reconciliation |

## DoorDash (DASH)
Primary source: DoorDash quarterly **shareholder letter** —
https://ir.doordash.com → Quarterly Results.

| metric | definition | where reported |
|---|---|---|
| total_orders | Total orders on the platform | Shareholder letter KPI table |
| marketplace_gov | Marketplace Gross Order Value ($) | Shareholder letter KPI table |
| monthly_active_users | MAUs | Shareholder letter |
| adjusted_ebitda | Company-defined Adjusted EBITDA | Shareholder letter + reconciliation |
| contribution_profit | Marketplace contribution profit | Shareholder letter |

## Filling rule
1. Open the primary source for the quarter.
2. Copy the figure exactly (note the unit — $M vs millions of trips).
3. Paste the `source_url` (deep-link to the PDF/page) and set `verified=TRUE`.
4. Leave `verified=FALSE` for anything you couldn't tie to a primary source.
