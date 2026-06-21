# Consumer-Gig-Nowcast — Session Handoff

## THE DESTINATION (read this first)

The end goal across all my consumer modeling work is a Consumer Long/Short book. Not a
single-name pitch, not a sector model, not a backtest exercise — a structured framework that:

1. Reads each consumer subsector (lodging, restaurants, rideshare/gig, airlines, gaming,
   specialty retail) from clean alt-data with statistically defensible signal quality,
2. Surfaces cross-subsector pairs and within-subsector relative-value trades when signal
   divergence is materially larger than noise,
3. Feeds those trades as conviction/sizing inputs to a fundamental L/S book — the
   framework informs the discretionary view, it does not replace it.

This project (Consumer-Gig-Nowcast) is ONE subsector reader inside that broader book. The
parallel project at `C:\Users\dns81\OneDrive\Finance Models\Hospitality-Alt-Data-Dashboard`
is the second reader (lodging). The next ones planned: restaurants, airlines, gaming.

Every priority below ladders up to that destination. When in doubt about whether to build
something, ask: "Does this make the L/S book more credible — by adding a signal, sharpening
a pair, or removing a degree of freedom?" If yes, build it. If no, skip it.

## MACRO vs FUNDAMENTAL POSTURE (resolved — do not relitigate)

The L/S book is FUNDAMENTAL. No systematic macro overlay. Reasoning:

- The macro project at `C:\Users\dns81\OneDrive\Finance Models\Economic-Regime-Asset-
  Allocation-With-Fred-main` was disproven via vintage-data audit, gold-control benchmark,
  and cluster-aware hit-rate test. Reusing a disproven signal as an overlay compounds the
  problem rather than fixing it.
- L/S is structurally market-neutral by construction. A systematic macro overlay
  reintroduces timing risk and turns one clean strategy into two messy ones.
- Discretionary L/S pods don't use systematic macro overlays. Macro context is editorial,
  applied to gross exposure and conviction sizing judgmentally — not as a parameter.
- Every overlay adds degrees of freedom. The whole methodology bar across these projects
  has been about REMOVING DOFs.

What we DO with the macro project: it stays alive as a separate INFORMATIONAL reader, the
same way Hospitality and Consumer-Gig are subsector readers. Surface the current regime
label and risk_on score on the L/S dashboard so a PM (or me) can read it judgmentally. Do
NOT let it programmatically adjust net exposure, position sizes, or signal weights. Macro
is context, not a knob.

## PROJECT LOCATION

`C:\Users\dns81\OneDrive\Finance Models\Consumer-Gig-Nowcast` — not yet a git repo.

## ARCHITECTURAL TEMPLATE

`C:\Users\dns81\OneDrive\Finance Models\Hospitality-Alt-Data-Dashboard` is the reference
architecture. It already follows the honest-numbers methodology I want here: lead the
README with the nowcast finding, present overlay studies as appendices with bootstrap CIs,
flag anything that doesn't survive significance testing openly. Match that shape — not
code line-for-line, but the deliverable structure (src/, data/, outputs/, pyproject.toml,
ruff + mypy + pytest gate, optional Streamlit dashboard, honest-numbers README).

The macro project at `C:\Users\dns81\OneDrive\Finance Models\Economic-Regime-Asset-
Allocation-With-Fred-main` is the gold standard for openly disproving your own claims —
vintage-data audit chain, gold attribution, cluster-aware hit-rate test. That methodology
bar is what I expect on every subsector reader.

## THESIS UNDER TEST FOR THIS SUBSECTOR

NYC TLC reports actual dispatched-trip counts monthly per base_name. Uber and Lyft each
have dispatched bases tagged in the data, so the monthly series is real ground truth for
the largest US rideshare market. Claim: NYC dispatched-trip YoY growth tracks UBER/LYFT
*global* Mobility-trip YoY growth, and lands ~6 weeks before companies print. If true,
this is a free, name-level pre-earnings nowcast. The claim is NOT yet tested — only the
data plumbing is in place.

## WHAT'S BUILT AND WORKING

- `src/data/nyc_tlc.py` — Socrata pull from dataset 2v9c-2k7f, server-side SUM/GROUP BY,
  monthly 2019-01 through 2026-03 (87 months, UBER + LYFT). Sanity checks pass: COVID
  trough at 2020Q2, UBER > LYFT every month.
- `src/data/cache.py` — CSV cache, 24h TTL.
- `src/data/net.py` — tenacity retry/backoff.
- `src/analysis.py::nyc_quarterly()` — builds complete-quarters-only YoY series with
  UBER/LYFT ratio. ~80 lines.
- `config.py` — module-level constants, optional `.env` for `SOCRATA_APP_TOKEN`.
- `data/nyc_tlc_trips.csv` — 87 months of UBER + LYFT NYC trips.
- `data/KPI_SOURCES.md` — primary-source documentation for UBER and DASH KPIs.
- `data/kpi_ground_truth.csv` — 12 placeholder rows, all `verified=FALSE`, blank values.
  **This is the gap that blocks the nowcast test.**

## WHAT IS NOT YET DONE (every item ladders to the L/S destination)

### 1. Fill the KPI ground-truth CSV
All 12 rows are blank/unverified. Why it matters for the L/S book: the nowcast is the
proof that this subsector reader has predictive content. Until it's tested against actual
KPIs, this subsector cannot contribute a signal to the book.

Primary sources: UBER → investor.uber.com → Quarterly Earnings; DASH → ir.doordash.com →
Quarterly Results. Need ~2019Q1 onwards for each metric in `KPI_SOURCES.md`. My parallel
fundamental work that may help cross-check:
- `C:\Users\dns81\OneDrive\Documents\Uber Lyft Doordash Comps Model.xlsx`
- `C:\Users\dns81\OneDrive\Documents\Uber updated DCF.xlsx`
- `C:\Users\dns81\OneDrive\Investment notes\UBER 10-q 2025 q3.docx`
- `C:\Users\dns81\OneDrive\Investment notes\UBER 2025 10-q q3 notes.docx`
- `C:\Users\dns81\OneDrive\Documents\UBER Stock Pitch.docx`

### 2. The nowcast test itself
Bridge NYC quarterly YoY → reported global mobility_trips YoY. Compute lead/lag
correlation, levels-of-YoY correlation, AND deseasonalized MoM correlation. The hotels
project learned that levels-of-YoY is co-trend inflated and over-states fit; deseasonalized
MoM is the honest read. Use paired block-bootstrap for p-values (NOT naive — quarters
within a fiscal year cluster). Report n, lead-lag in weeks, and whether 95% CI excludes
zero. Headline metric: deseasonalized MoM Pearson r and its bootstrap CI.

Why it matters for the L/S book: signal quality determines position sizing. A subsector
reader with r ≈ 0.4 deseasonalized contributes a small but real sleeve; r ≈ 0.1
contributes nothing. The book's position-sizing rule needs this number, per name.

### 3. DASH-side alt-data
DoorDash isn't in NYC TLC. Need a different proxy: App Store rank scraping for DoorDash +
Uber Eats apps, BLS Food Services employment, Google Trends on "DoorDash" / "Uber Eats",
or DOT/BLS bureau data on delivery activity. Pick ONE clean signal and prove it on DASH
before broadening. Working thesis: order-growth proxies lead `total_orders` KPI by 4-8 weeks.

Why it matters for the L/S book: DASH is the natural short candidate against a long UBER
(or vice versa) — pure-play delivery vs platform that already won Mobility. Without a DASH
signal, that within-subsector pair doesn't exist.

### 4. Risk-overlay study (SECONDARY appendix, not headline)
Once the nowcast lead is statistically defended, build the trading-overlay study as an
appendix — gate long position on signal sign, report deployed Sharpe, total Sharpe with
cash drag, max drawdown, all with bootstrap CIs. Frame as risk overlay, NOT alpha. Match
the hotels project's appendix style.

Why it matters for the L/S book: the overlay is the dollar-translation of the signal. The
book sizes positions by signal strength, but the overlay study tells me whether the
historical translation of "signal-on → long" actually delivered. Both numbers go in the
position-sizing logic.

### 5. CROSS-PROJECT L/S CONSTRUCTION LAYER (the destination)
Once at least two subsector readers (this one + Hospitality) have statistically-defended
signals, build the L/S construction layer. This may live as its own repo or under one of
the subsector projects — design call to be made then. Components:

- **Within-subsector pairs:** rank names by subsector signal, long top quartile, short
  bottom quartile of the same subsector. Sector-neutral by construction.
- **Cross-subsector pairs:** long franchisor hotels / short cruises if TSA mix favors
  business travel; long UBER Mobility / short DASH if rideshare normalizes faster than
  delivery; etc. Each pair documented with the specific signal divergence that triggers it.
- **Book-level risk constraints:** net exposure (target ~0), beta-neutral via SPY OLS,
  per-subsector concentration limits, per-name concentration limits. NO macro-overlay
  net-exposure adjustment — book stays structurally hedged by construction.
- **Bootstrap inference on the L/S spread:** reuse the macro project's block-bootstrap
  code. Test the L/S long-minus-short return for significance against a 50% top-decile-long
  / 50% short-SPY control benchmark, same shape as the macro project's 50/30/20
  gold-control.
- **Macro context panel:** import the regime label and risk_on score from the macro
  project as INFORMATIONAL display. Do not let it adjust positions. The PM reads it; the
  book doesn't.
- **Production hooks:** weekly signal generation, daily dashboard, IBKR paper-trading
  execution if I want live tracking.

### 6. Repo hygiene
`git init`, README, `pyproject.toml` + `uv.lock`, ruff + mypy + pytest gate, CI workflow
once the analysis runs end-to-end. Use the hotels project's `pyproject.toml` as the
starting template. No premature CI noise — get the analysis working first, then enforce
the gate.

## STANDING METHODOLOGY (carry into every test)

- Lead with the headline finding. Report what fails significance openly.
- p < 0.05 is the bar. Cluster-aware tests for any time-series data; paired block
  bootstrap with 6-month blocks for small samples.
- No back-dating. If a signal becomes a live track record, the start date is the date
  it went live, period.
- Deseasonalized MoM beats levels-of-YoY for correlation claims.
- Honest-numbers framing in the README — every claim defended or openly disproven.
- Terse responses. No trailing summaries.
- No destructive git, no `--no-verify`, no 2FA tampering.

## ENVIRONMENT

Windows 11. PowerShell or Bash (git-bash POSIX) — both available. Python via uv. Hotels
project already uses uv (`uv run python -m src.pipeline`). All work stays local. Nothing
pushes to a remote without explicit approval.

## SUGGESTED FIRST MOVES FOR A NEW SESSION

Read `src/analysis.py`, `src/data/nyc_tlc.py`, and `data/KPI_SOURCES.md` so you have
current state in context. Then **ask** whether the user wants to:

- (a) help fill the KPI ground-truth CSV from UBER/DASH IR primary sources (slow careful
  manual work — but it unlocks the nowcast test which unlocks everything else);
- (b) sketch the nowcast-test code that joins the NYC quarterly series against the
  (mostly-empty) KPI CSV with proper block-bootstrap inference, so it's ready the moment
  KPIs are filled;
- (c) start the DASH-side alt-data prototype (App Store rank scraping + Google Trends),
  to broaden coverage in parallel.

Don't start any of these without asking which the user wants first. And every choice
should be made with the L/S destination in mind — "does this make the book more credible"
is the gating question.
