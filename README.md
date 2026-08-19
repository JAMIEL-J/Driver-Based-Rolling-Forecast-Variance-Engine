<div align="center">

# 📊 HubSpot Driver-Based Rolling Forecast & Variance Engine

**Driver-based forecasting and variance analysis for HubSpot Inc. (CIK 1404655) — built entirely from public SEC data.**

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.55-FF4B4B?logo=streamlit&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-1.0-FFF000?logo=duckdb&logoColor=black)
![Plotly](https://img.shields.io/badge/Plotly-6.9-3F4F75?logo=plotly&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-2.0-150458?logo=pandas&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-1.26-013243?logo=numpy&logoColor=white)
![Verification](https://img.shields.io/badge/verification-all%20gates%20pass-22c55e)
![Repo size](https://img.shields.io/badge/repo%20size-5.1%20MB-94a3b8)

> **The question:** which revenue driver carries the highest forecast risk into 2026-Q3 → 2027-Q2?
>
> **The answer:** **ASRPC (price)** — 37/62 forecast-vs-actual quarters clear the pinned noise floor
> (customer volume 1/62, services mix 0/62). Net income is an opex story, not a revenue story.

</div>

---

## ✨ Features

| | |
|---|---|
| 🗄️ **30 quarters of actuals** | 2019-Q1 → 2026-Q2 ingested from SEC EDGAR (Company Facts, 8-K press releases) and earnings-call transcripts, cross-checked against primary sources |
| 🔮 **18-vantage rolling forecast** | 1-quarter-ahead forecasts validated against predefined accuracy gates (drivers ≤ 3% mean abs % error) |
| 🎯 **11 driver-based scenarios** | Net-adds shocks, ASRPC growth shifts, slowdown-persistence and reversion-to-trend — from a validated revenue identity (`sub_rev = ASRPC × avg customers / 4000`, mean abs err 0.13%) |
| 🔬 **62-pair variance decomposition** | Price / volume / mix effects per forecast-vs-actual pair, plus net-income effects (revenue, opex, interest, tax) — exact reconciliation, signal separated from noise by a pinned noise floor |
| 📝 **Per-pair narratives** | Every pair gets a plain-language explanation of what moved and why |
| 🖥️ **Streamlit dashboard** | Every chart traces back to the original engine outputs — enforced by an automated verification gate |

## 🧠 The engine

```
SEC EDGAR + press releases + transcripts
        │
        ▼
  ┌─────────────┐    ┌──────────────────┐    ┌───────────────────┐
  │   Ingest    │───▶│ Rolling forecast │───▶│ Driver scenarios  │
  │  (DuckDB)   │    │  (18 vantages)   │    │      (11)         │
  └─────────────┘    └──────────────────┘    └───────────────────┘
        │                      │                      │
        ▼                      ▼                      ▼
  ┌─────────────────────────────────────────────────────────┐
  │            Variance decomposition (62 pairs)            │
  │      price / volume / mix + revenue / opex / tax        │
  └─────────────────────────────────────────────────────────┘
        │
        ▼
  ┌─────────────────────────────────────────────────────────┐
  │              Streamlit dashboard (5 views)              │
  └─────────────────────────────────────────────────────────┘
```

## 🖥️ Dashboard & UI design

Designed for finance review — one glance, no training.

- **Single-column, full-width layout** — every chart gets the entire viewport; no cramped grids, no horizontal scrolling
- **KPI header cards** — sign-first deltas (`-$14.4M vs forecast`), green = favourable / red = unfavourable, help tooltips on every metric
- **Five tabbed views** — Latest quarter · Forecast vs actual · Variance waterfall · Scenarios · Driver bias & signal
- **"How to read" captions** under every chart — each visualization explains itself in one line
- **Consistent $M units** end-to-end (titles, axes, labels, tooltips) with formatted hover labels (`$926.2M`)
- **Scenario fan with friendly names** — 11 scenarios as lines + markers ("Net adds +1,500", "ASRPC growth +0.30pp"), closest-point hover, styled tooltips
- **True 1Q-ahead rolling view** — latest vantage per period end, not a zigzag of every horizon
- **Light theme locked** via `.streamlit/config.toml` — identical rendering in every browser
- **Method & gates expander** — the discipline behind the numbers, one click away

## 🗂️ Project structure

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

scripts/                  # Data acquisition + verification,
│                         # organized by pipeline stage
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

## 🚀 Quick start

```bash
# 1. Install
pip install -r requirements.txt

# 2. Run the dashboard (reads committed data/processed — works immediately)
streamlit run src/fpa/dashboard.py

# 3. Regenerate everything from scratch (optional)
cd src
python -m fpa.ingest
python -m fpa.rolling
python -m fpa.drivers
python -m fpa.variance
python -m fpa.narrative
```

## ✅ Verification

Every claim in the dashboard is gate-checked against the engine files:

| Gate | Checks |
|---|---|
| `scripts/phase1_ingest/verify_ingest.py` | Spot-check vs primary sources |
| `scripts/phase2_rolling/validate_rolling.py` | Forecast accuracy gates (drivers ≤ 3% MAPE) |
| `scripts/phase4_variance/check_variance.py` | Decomposition reconciles for every pair |
| `scripts/phase4_variance/check_sensitivity.py` | Conclusions robust to convention + noise floor |
| `scripts/phase5_dashboard/check_dashboard_sources.py` | Every chart traces to engine files |

## 📦 Data

- **`data/processed/`** — engine outputs, committed. The dashboard and all
  gates read these, so a fresh clone runs immediately.
- **`data/raw/`** — source data (SEC filings, press releases, transcripts).
  Kept local only; regenerate with the acquisition scripts in `scripts/`.

## ☁️ Deployment

Streamlit Community Cloud: point the deploy at `src/fpa/dashboard.py` with
`requirements.txt` — the repo contains everything the dashboard needs, and
`.streamlit/config.toml` locks the light theme.