# HubSpot Driver-Based Rolling Forecast & Variance Engine

A driver-based forecasting and variance-analysis engine for HubSpot Inc.
(CIK 1404655), built entirely from public data: SEC EDGAR filings (Company
Facts API, 8-K press releases), earnings releases, and earnings-call
transcripts. It answers one question: **which revenue driver carries the
highest forecast risk — and why?**

The answer, backed by a pinned noise floor and a full sensitivity sweep:
**ASRPC (price)** — 37 of 62 forecast-vs-actual quarters clear the floor,
versus 1/62 for customer volume and 0/62 for services mix.

## What the engine does

- **Ingests 30 quarters of actuals** (2019-Q1 → 2026-Q2) from SEC filings and
  press releases into a DuckDB, cross-checked against primary sources.
- **Builds an 18-vantage rolling forecast** (1-quarter-ahead), validated
  against predefined accuracy gates (drivers ≤ 3% mean absolute % error).
- **Projects 11 driver-based scenarios** — net-adds shocks, ASRPC growth
  shifts, slowdown-persistence and reversion-to-trend — from validated driver
  trends (revenue identity: `sub_rev = ASRPC × avg customers / 4000`, mean
  abs err 0.13%).
- **Decomposes every forecast-vs-actual pair** (62 pairs) into price / volume
  / mix effects plus net-income effects (revenue, opex, interest, tax), with
  exact reconciliation and a pinned noise floor separating signal from noise.
- **Generates a per-pair narrative** explaining what moved and why.
- **Renders everything in a Streamlit dashboard** where every chart traces
  back to the original engine outputs — verified by an automated gate.

## Dashboard & UI design

The dashboard is designed for finance review: one glance, no training.

- **Single-column, full-width layout** — every chart gets the entire
  viewport; no cramped side-by-side grids, no horizontal scrolling.
- **KPI header cards** with sign-first deltas (green = favourable,
  red = unfavourable, e.g. `-$14.4M vs forecast`) and help tooltips
  explaining each metric.
- **Five tabbed views** — Latest quarter, Forecast vs actual, Variance
  waterfall, Scenarios, Driver bias & signal — so each question has one
  dedicated screen.
- **"How to read" captions under every chart** — each visualization explains
  itself in one line, so the numbers never sit unexplained.
- **Consistent units** — revenue charts are $M end-to-end (titles, axes,
  labels, tooltips), with formatted hover labels (`$926.2M`) instead of raw
  values.
- **Scenario fan with friendly names** — 11 scenarios as lines + markers
  with readable labels ("Net adds +1,500", "ASRPC growth +0.30pp"), closest-
  point hover, and styled tooltips.
- **True 1Q-ahead rolling view** — the rolling behavior chart plots the
  latest vantage per period end, not a zigzag of every horizon.
- **Light theme locked** via `.streamlit/config.toml` — identical rendering
  in every browser, no dark-mode surprises.
- **Method & gates expander** — the discipline behind the numbers (driver
  identity, noise floor, decomposition convention, tax/opex rules) is one
  click away, never in the way.

## Project files

```
src/fpa/                  # The engine
├── ingest.py             # Load statements + KPIs into DuckDB
├── statements.py         # Financial statements from SEC Company Facts
├── rolling.py            # Multi-vantage rolling forecast
├── drivers.py            # Driver trends + scenario projections
├── variance.py           # Forecast-vs-actual decomposition
├── narrative.py          # Per-pair narrative generation
├── schema.py             # DuckDB schema
└── dashboard.py          # Streamlit dashboard

scripts/                  # Data acquisition + verification, organized by
│                         # pipeline stage (acquisition, ingest, rolling,
│                         # drivers, variance, dashboard)
data/processed/           # Engine outputs (committed):
│   ├── fpa.duckdb        #   statements, KPIs, actuals
│   ├── rolling_forecasts.csv
│   ├── forecast_scenarios.csv
│   ├── variance_decomposition.csv
│   ├── driver_bias.csv
│   ├── forecast_base.csv
│   └── narratives.csv
.streamlit/config.toml    # Light-theme lock
requirements.txt
```

## Run

From the project root:

```bash
# Full pipeline (regenerates data/processed)
python -m fpa.ingest
python -m fpa.rolling
python -m fpa.drivers
python -m fpa.variance
python -m fpa.narrative

# Dashboard
streamlit run src/fpa/dashboard.py
```

## Verification

Every claim in the dashboard is gate-checked against the engine files:

```bash
python scripts/phase1_ingest/verify_ingest.py          # Spot-check vs primary sources
python scripts/phase2_rolling/validate_rolling.py      # Forecast accuracy gates
python scripts/phase4_variance/check_variance.py       # Decomposition reconciles for every pair
python scripts/phase4_variance/check_sensitivity.py    # Conclusions robust to convention + noise floor
python scripts/phase5_dashboard/check_dashboard_sources.py  # Every chart traces to engine files
```

## Data

- `data/processed/` — engine outputs, committed. The dashboard and all
  verification gates read these, so a fresh clone runs immediately.
- `data/raw/` — source data (SEC filings, press releases, transcripts).
  Kept local only; regenerate it with the acquisition scripts in `scripts/`.

## Deployment (Streamlit Community Cloud)

Point the deploy at `src/fpa/dashboard.py` with `requirements.txt` — the repo
contains everything the dashboard needs (`data/processed/`), and
`.streamlit/config.toml` locks the light theme.