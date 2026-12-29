# PROOF.md — Verified Claims & Evidence (`Driver-Based-Rolling-Forecast-Variance-Engine`)

Quick verification index for reviewers. Audited against repository commit state on 2026-12-29.

| # | Verified Claim | Exact Value | Where to Verify (under 2 min) |
|---|---|---|---|
| 1 | DuckDB actuals row counts | `kpi_quarterly`: **30 rows** (`2019-03-31` to `2026-06-30`); `financials_quarterly`: **31 rows** (`2019-03-31` to `2026-09-30`); `derived_metrics`: **29 rows**; `financials_meta`: **1,107 rows** | `data/processed/fpa.duckdb` |
| 2 | 18 rolling forecast vantages | 18 quarterly `as_of` dates: `2022-03-31` through `2026-06-30`, each projecting **4 quarters ahead** (`horizon` 1-4) | `src/fpa/rolling.py` lines 3, 35, 76-81; `data/processed/rolling_forecasts.csv` (`as_of` column, 9,504 rows) |
| 3 | Accuracy gates (Gate A & B) | Run on **5 vantages** at **1Q-ahead** (EWMA `lam=0.5`): `customers` MAPE **0.47%** (MAE **1,042.80**), `asrpc` MAPE **1.51%** (MAE **$171.72**), `revenue` MAPE **1.23%** (MAE **$8,467.10K**). All 3 pass `<= 3.0%` Gate A. Gate B selects `ewma` (113.8% vs 115.9% combined op_inc+net_inc MAPE) | `python3 scripts/phase2_rolling/validate_rolling.py` (lines 36-39, 67, 88-105); `data/processed/forecast_error_metrics.json` |
| 4 | Revenue identity accuracy | `sub_rev = ASRPC x avg_customers / 4000`: mean abs error **0.1278%** (rounds to 0.13%), max **0.5440%** across **29** quarters | `data/processed/fpa.duckdb` (`kpi_quarterly`); note `scripts/phase3_drivers/validate_driver_identity.py` lines 33-34 contain a `/1000.0` bug instead of `/4000.0` |
| 5 | 62 variance pairs & reconciliation | **62** unique `(as_of, period_end)` pairs; revenue gap = `volume + price + mix + residual`, worst residual **+0.00 $K**; net income worst residual **+0.07 $K** (pre-tax > 0) | `python3 scripts/phase4_variance/check_variance.py`; `src/fpa/variance.py` lines 7-19; `data/processed/variance_decomposition.csv` (420 rows) |
| 6 | Noise-floor signal counts | `price`: **37/62** `signal` (25 `noise`); `volume`: **1/62** `signal` (61 `noise`); `mix`: **0/62** `signal` (62 `noise`). Floor = `mean_abs_pct_by_horizon[line][h] x |forecast|` | `data/processed/variance_decomposition.csv` (`driver`, `status`, `floor` cols); `data/processed/forecast_error_metrics.json`; `src/fpa/variance.py` lines 21-23, 67-71 |
| 7 | 11 scenarios | `base`, `net_adds+750`, `net_adds+1500`, `net_adds-750`, `net_adds-1500`, `asrpc_g+0.0015`, `asrpc_g+0.0030`, `asrpc_g-0.0015`, `asrpc_g-0.0030`, `reversion_to_trend`, `slowdown_persists` | `data/processed/forecast_scenarios.csv` (`scenario` column, 528 rows) |
| 8 | Dashboard views | **6 tabs** (`Latest quarter`, `Forecast vs actual`, `Variance waterfall`, `Scenarios`, `Driver bias & signal`, `Cash Flow Bridge`) | `src/fpa/dashboard.py` lines 285-286 |
| 9 | Narrative engine | Deterministic rule-based Python string templates (no LLM) | `src/fpa/narrative.py` lines 1-90 |

## Scope Disclosures
- **Net income error is high:** 5-vantage EWMA MAPE is **65.73%** (1Q), **122.87%** (2Q), **76.56%** (3Q), **334.09%** (4Q); across all 66 actual-vs-forecast pairs in `rolling_forecasts.csv` against `financials_quarterly`, range is **-523.6% to +819.1%** (MAPE **132.86%**).
- **No deployed Streamlit URL** is documented in the repository.
