# HubSpot Driver-Based Rolling Forecast & Variance Engine

A driver-based rolling forecast and variance engine for HubSpot Inc. (CIK 1404655),
built entirely from public sources: SEC EDGAR filings (Company Facts API, 8-K
press releases), earnings releases, and earnings-call transcripts.

The pipeline ingests 30 quarters of actuals (2019-Q1 .. 2026-Q2), produces a
multi-vantage rolling forecast (18 forecast vantages, 1-quarter-ahead), projects
11 driver-based scenarios, decomposes every forecast-vs-actual pair into
price/volume/mix effects, and renders everything in a Streamlit dashboard where
every chart traces back to the original engine outputs.

## Repository layout

```
├── src/fpa/                  # Engine (the pipeline)
│   ├── ingest.py             # Phase 1: load raw data into DuckDB
│   ├── statements.py         # Financial statements from Company Facts
│   ├── rolling.py            # Phase 2: multi-vantage rolling forecast
│   ├── drivers.py            # Phase 3: driver trends + scenario projections
│   ├── variance.py           # Phase 4: forecast-vs-actual decomposition
│   ├── narrative.py          # Phase 4: per-pair narrative generation
│   ├── schema.py             # DuckDB schema
│   └── dashboard.py          # Phase 5: Streamlit dashboard
├── scripts/
│   ├── phase0_data_acquisition/   # EDGAR / PR / transcript fetch + extraction
│   ├── phase1_ingest/             # Load KPIs into the DB + ingest verification
│   ├── phase2_rolling/            # Rolling forecast validation gates
│   ├── phase3_drivers/            # Driver identity validation
│   ├── phase4_variance/           # Decomposition + sensitivity checks
│   └── phase5_dashboard/          # Dashboard chart-source verification
├── data/
│   ├── raw/                       # Source data — LOCAL ONLY, not committed
│   │                              # (regenerable via scripts/phase0_data_acquisition)
│   └── processed/                 # Engine outputs (DuckDB + CSVs) — committed
├── docs/                          # Phase confirmations, plan, constraints
└── requirements.txt
```

## Pipeline phases

| Phase | Where | What it does |
|-------|-------|--------------|
| 0 | `scripts/phase0_data_acquisition/` | Fetch SEC Company Facts, 8-K press releases, earnings-call transcripts; extract KPIs; verify XBRL tag availability |
| 1 | `src/fpa/ingest.py`, `scripts/phase1_ingest/` | Load statements + KPIs into `data/processed/fpa.duckdb`; spot-check against primary sources |
| 2 | `src/fpa/rolling.py`, `scripts/phase2_rolling/` | 18-vantage rolling forecast (1Q-ahead); validate accuracy against predefined gates |
| 3 | `src/fpa/drivers.py`, `scripts/phase3_drivers/` | Driver trends (customers, ASRPC) + 11 scenario projections (net adds, ASRPC growth, slowdown/reversion) |
| 4 | `src/fpa/variance.py`, `scripts/phase4_variance/` | Price/volume/mix decomposition per pair; sensitivity of conclusions to convention + noise floor |
| 5 | `src/fpa/dashboard.py`, `scripts/phase5_dashboard/` | Streamlit dashboard; every chart verified against the engine files |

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

## Verification gates

```bash
python scripts/phase1_ingest/verify_ingest.py          # Phase 1 spot-check vs primary sources
python scripts/phase2_rolling/validate_rolling.py      # Phase 2/3 accuracy gates (A: drivers <= 3% MAPE)
python scripts/phase4_variance/check_variance.py       # Phase 4 decomposition reconciles for every pair
python scripts/phase4_variance/check_sensitivity.py    # Conclusion robust to convention + noise floor
python scripts/phase5_dashboard/check_dashboard_sources.py  # Every dashboard chart traces to engine files
```

## Data

- `data/raw/` — source data: SEC Company Facts JSON, press releases (`prs/`),
  earnings-call transcripts (`transcripts/`), KPI extraction logs, PR manifest.
  All public data. **Kept local only (gitignored)** — regenerate it with the
  Phase 0 scripts (`fetch_company_facts.py`, `fetch_prs_edgar.py`,
  `extract_all_transcripts.py`, ...) before re-running Phase 0/1 checks.
- `data/processed/` — engine outputs, committed: `fpa.duckdb` (statements,
  KPIs, actuals) plus CSVs (`rolling_forecasts.csv`, `forecast_scenarios.csv`,
  `variance_decomposition.csv`, `driver_bias.csv`, `forecast_base.csv`,
  `narratives.csv`). The dashboard and all verification gates read these, so
  a fresh clone can run the dashboard immediately.

## Deployment (Streamlit Community Cloud)

Point the deploy at `src/fpa/dashboard.py` with `requirements.txt` — the repo
contains everything the dashboard needs (`data/processed/`), and
`.streamlit/config.toml` locks the light theme.

## Docs

`docs/` contains the phase confirmation reports (PHASE0..5), the locked project
plan, the agent constraint file (GEMINI.md), and the skill definition (SKILL.md).