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

![HubSpot Revenue Variance Signal vs Noise Floor](docs/variance_preview.png)

## ✨ Features

| | |
|---|---|
| 🗄️ **30 quarters of actuals** | 2019-Q1 → 2026-Q2 ingested from SEC EDGAR (Company Facts, 8-K press releases) and earnings-call transcripts, cross-checked against primary sources |
| 🔮 **18-vantage rolling forecast** | 1-quarter-ahead forecasts validated against predefined accuracy gates (drivers ≤ 3% mean abs % error) |
| 🎯 **11 driver-based scenarios** | Net-adds shocks, ASRPC growth shifts, slowdown-persistence and reversion-to-trend — from a validated revenue identity (`sub_rev = ASRPC × avg customers / 4000`, mean abs err 0.13%) |
| 🔬 **62-pair variance decomposition** | Price / volume / mix + residual effects per forecast-vs-actual pair, plus net-income effects (revenue, opex, interest, tax) — exact reconciliation, signal separated from noise by a pinned noise floor |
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
  │      price / volume / mix + residual + opex / tax        │
  └─────────────────────────────────────────────────────────┘
        │
        ▼
  ┌─────────────────────────────────────────────────────────┐
  │              Streamlit dashboard (6 tabs)              │
  └─────────────────────────────────────────────────────────┘
```

## 🖥️ Dashboard & UI design

Designed for finance review — one glance, no training.

- **Single-column, full-width layout** — every chart gets the entire viewport; no cramped grids, no horizontal scrolling
- **KPI header cards** — sign-first deltas (`-$14.4M vs forecast`), green = favourable / red = unfavourable, help tooltips on every metric
- **Six tabbed views** — Latest quarter · Forecast vs actual · Variance waterfall · Scenarios · Driver bias & signal · Cash Flow Bridge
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

---

## 💵 Cash Flow Bridge Extension (2019-Q1 → 2026-Q3)

Shows why HubSpot's GAAP Net Income differs from Operating Cash Flow and Free Cash Flow across **31 quarters** (`2019-Q1`–`2026-Q3`).

### Key Findings
- **Primary NI-to-OCF driver:** **Share-Based Compensation (SBC)** explains **73.79%** (**\$2,498.39M**) of the cumulative **\$3,385.94M** NI-to-OCF gap across all 31 quarters, followed by **Deferred Revenue Change** (**24.44%**, **\$827.58M**) and **D&A** (**17.89%**, **\$605.77M**), partially offset by **Other Working Capital** (**-12.26%**, **-\$415.04M**) and **Other Non-Cash** (**-3.86%**, **-\$130.76M**).
- **Strong Q4 seasonality:** Q4 averages **24.23% OCF margin** and **18.14% FCF margin** (driven by **\$67.89M** avg deferred revenue inflow from annual renewals), whereas Q2 is the seasonal trough (**11.60% OCF margin**, **5.87% FCF margin**).
- **Driver linkage:** Normalized deferred revenue (`def_rev_change / revenue`) correlates at **`r = 0.3794`** with YoY revenue growth (`kpi_quarterly`), while raw dollar deferred revenue vs `net_new_customers` is **`r = 0.2695`** (damped by Q4 renewal seasonality).
- **Top 3 QoQ OCF swings:** `2020-Q2 → 2020-Q3` (**+\$72.36M**), `2025-Q3 → 2025-Q4` (**+\$60.08M** on a +\$122.5M Q4 deferred revenue surge), and `2020-Q1 → 2020-Q2` (**-\$56.70M**).

### Deliverables
- **Excel Workbook:** [`data/processed/hubspot_cash_flow_bridge.xlsx`](data/processed/hubspot_cash_flow_bridge.xlsx) — 5 sheets (`Data`, `Bridge`, `Analysis`, `Checks`, `Commentary`) with **100% live formulas** in `Bridge` (zero hardcoded numbers).
- **Streamlit Tab 6:** `Cash Flow Bridge` tab in [`src/fpa/dashboard.py`](src/fpa/dashboard.py) with quarter-selectable bridge waterfall and NI/OCF/FCF trend lines.
- **Verification Gate:** [`scripts/phase6_cashflow/check_cashflow_bridge.py`](scripts/phase6_cashflow/check_cashflow_bridge.py) (enforces `0.0` unexplained OCF variance across all 31 quarters and zero hardcoded Bridge cells).

### FCF Definition & XBRL Tag Limits
- **FCF definition:** `FCF (SaaS) = Operating Cash Flow − PP&E CapEx (PaymentsToAcquirePropertyPlantAndEquipment) − Capitalized Software (PaymentsToDevelopSoftware)`. Both `fcf_saas` and `fcf_ppe_only` are reported in `cash_flow_bridge.csv` and the Excel `Bridge` sheet.
- **Tag substitution:** `IncreaseDecreaseInDeferredRevenue` has **0** entries post-2019 in SEC Company Facts; HubSpot reports deferred revenue cash flows under `IncreaseDecreaseInContractWithCustomerLiability` (**31/31** quarters).
- **Partial-series tag:** `IncreaseDecreaseInOperatingLeaseLiability` appears in only **5/31** quarters (`2023-Q1`–`2024-Q3`) and is rolled into `other_non_cash`.
- **Footnote rounding:** `AmortizationOfDeferredSalesCommissions` exhibits minor \$0.1M–\$0.3M annual sum rounding in 2019, 2021, and 2022.

### Hand-Checked Quarters vs SEC Filings ($K)
| Quarter | Source Filing | Net Income | SBC | D&A | Deferred Rev | Reported OCF | PP&E CapEx | Cap Software | FCF (SaaS) | Bridge Diff |
|---|---|---|---|---|---|---|---|---|---|---|
| **2026-Q3** (`2026-09-30`) | Q3 2026 10-Q / 8-K | 82,971 | 127,120 | 46,178 | -23,286 | 238,027 | 16,021 | 38,702 | 183,304 | **0.0** |
| **2026-Q2** (`2026-06-30`) | Q2 2026 10-Q (6M YTD − Q1) | 43,338 | 128,483 | 44,396 | 21,075 | 222,755 | 19,652 | 39,953 | 163,150 | **0.0** |
| **2025-Q4** (`2025-12-31`) | FY2025 10-K − 9M 2025 10-Q | 54,426 | 132,399 | 38,569 | 122,508 | 247,430 | 13,450 | 30,269 | 203,711 | **0.0** |

> *Note on 2026-Q3 FCF reconciliation:* GAAP-basis FCF (SaaS) of **\$183.3M** reconciles to HubSpot's Q3 2026 reported non-GAAP FCF of **\$188.0M** after accounting for **\$4.7M** of restructuring cash payments excluded from non-GAAP OCF.
