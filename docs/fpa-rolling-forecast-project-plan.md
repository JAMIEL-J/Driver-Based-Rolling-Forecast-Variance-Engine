# Driver-Based Rolling Forecast & Variance Engine — Project Plan

## Locked Company
**HubSpot Inc.** (Ticker: HUBS | CIK: 1404655)
- Single-segment B2B SaaS, subscription revenue model
- Public since 2014, consistent quarterly XBRL-tagged filings
- Clean driver structure: customer count × ARPU (average revenue per customer), plus churn/expansion dynamics typical of subscription businesses
- Company Facts API endpoint: `https://data.sec.gov/api/xbrl/companyfacts/CIK0001404655.json`

## Business Question
**Which revenue driver — net customer volume, ARPU, or revenue retention quality (NRR/dollar retention) — carries the highest forecast risk for HubSpot over the next 4 quarters, and how much has each driver historically contributed to forecast error?**

Revised in Phase 1: gross churn is not disclosed anywhere (only net customer change is observable) — dropped as a fake derived driver rather than fabricated. Retention quality (NRR, dollar retention band) is a real disclosed metric, sourced from earnings call transcripts, and stands in as its own driver rather than a churn proxy.

This is the question an FP&A analyst actually gets asked before a board meeting: not "what's the number," but "what's the number sensitive to, and where should management focus if they want to protect it." The rolling forecast and variance decomposition exist to answer this — every phase in this plan serves this question, not the other way around.

Secondary question the model should also answer: given the historical accuracy of each driver's forecast, what's a realistic confidence range on next quarter's revenue — not a single-point estimate.

---

## Phase 0 — Scope Confirmation
- Company: HubSpot Inc. (locked above)
- Confirm at minimum 8 consecutive clean quarters of data before proceeding (spot-check for segment restatements, fiscal year changes — none expected here, but verify against actual filings)
- Lock deliverable definition: rolling forecast + automated variance decomposition + Streamlit dashboard + written methodology/findings

## Phase 1 — Data Acquisition
Two separate data streams — do not assume everything comes from one clean API pull.

**Stream A — Financial statements (structured, via API)**
- Pull via SEC EDGAR Company Facts API (CIK 0001404655)
- Extract quarterly Income Statement, Balance Sheet, Cash Flow Statement line items, last 3 years minimum

**Stream B — KPI/driver data (unstructured, manually compiled)**
- Customer count and Average Subscription Revenue Per Customer (ASRPC): disclosed every quarter in earnings releases and 10-Q/10-K MD&A prose — not in structured XBRL fields. Compile manually from quarterly earnings press releases and call transcripts.
- Customer Dollar Retention: disclosed every quarter, but often as a qualitative range ("high 80s") rather than a precise decimal. Record as a range where an exact figure isn't given.
- Net Revenue Retention (NRR): disclosed every quarter as a precise percentage — but it's a net figure (churn offset by expansion), so it cannot fully isolate churn on its own.
- **Known data-quality constraint:** churn cannot always be pulled as a single clean number. Where the required driver isn't available in a clean, precise form, derive it — e.g. churn ≈ 100% − customer dollar retention (accept the range), and use NRR as a secondary cross-check to sanity-test the derived churn trend against the combined churn+expansion signal. Document every derived figure and its source quarter explicitly — don't silently treat a derived/estimated number as equivalent to a reported one.

Load both streams into DuckDB, structured by fiscal period, with a clear source flag (API vs manually compiled vs derived) on every field.

### Phase 1 Checklist — Exact Fields to Pull

**Stream A: XBRL fields (via Company Facts API, `us-gaap` taxonomy tags)**

Income Statement:
- `Revenues` (total revenue)
- `RevenueFromContractWithCustomerExcludingAssessedTax` (subscription vs services split, if tagged separately)
- `CostOfRevenue`
- `GrossProfit`
- `ResearchAndDevelopmentExpense`
- `SellingGeneralAndAdministrativeExpense`
- `OperatingIncomeLoss`
- `InterestExpense` / `InterestIncomeExpenseNet`
- `NetIncomeLoss`
- `EarningsPerShareDiluted`

Balance Sheet:
- `CashAndCashEquivalentsAtCarryingValue`
- `ShortTermInvestments`
- `AccountsReceivableNetCurrent`
- `Assets` (total assets)
- `AccountsPayableCurrent`
- `ContractWithCustomerLiabilityCurrent` (deferred revenue — critical for SaaS)
- `LongTermDebtNoncurrent`
- `StockholdersEquity`
- `Liabilities` (total liabilities)

Cash Flow Statement:
- `NetCashProvidedByUsedInOperatingActivities`
- `NetCashProvidedByUsedInInvestingActivities`
- `NetCashProvidedByUsedInFinancingActivities`
- `DepreciationDepletionAndAmortization`
- `ShareBasedCompensation`

**Stream B: KPI fields (manually compiled from earnings releases/10-Q MD&A, per quarter)**
- Total customer count (end of period)
- Net new customers added (period)
- Average Subscription Revenue Per Customer (ASRPC)
- Net Revenue Retention (NRR) — precise %, usually given
- Customer Dollar Retention — often a range ("high 80s"); record as given, flag as range
- Source link/citation for each pulled quarter (earnings release URL or 10-Q section) — required for every manually compiled figure, no exceptions

**DuckDB schema (minimum tables)**
- `financials_quarterly` — one row per fiscal period, columns = every XBRL field above, plus `source = 'xbrl_api'`
- `kpi_quarterly` — one row per fiscal period, columns = customer count, net adds, ASRPC, NRR, customer_dollar_retention_low, customer_dollar_retention_high, plus `source = 'manual'` or `'derived'`, plus `source_url`
- `derived_metrics` — churn estimate, computed as 100% − customer_dollar_retention, with `derivation_method` column documenting the formula used

**Definition of done for Phase 1:** both tables populated for at least 12 consecutive quarters, every manual/derived field has a non-null source, and 3 spot-checked quarters match the original filing numbers exactly before moving to Phase 2.

## Phase 2 — Driver Model Build
- Revenue: reconstruct from drivers — customer count growth × ARPU trend — not a flat top-line growth assumption
- Opex: break into major buckets (COGS, S&M, R&D, G&A) as % of revenue, benchmarked against HubSpot's actual historical ratios
- Link into a full 3-statement model — this is infrastructure supporting the forecast, not the end deliverable
- Handle circularity (interest expense ↔ cash balance ↔ debt) with an iterative solver — plain Python loop, converge to tolerance

## Phase 3 — Forecast Engine
- Build rolling forecast: model re-forecasts next 4 quarters each time a new actual quarter is ingested
- Add scenario toggles: best/base/worst case on key drivers (customer growth rate, ARPU trend, margin)

## Phase 4 — Variance Analysis (core FP&A deliverable)
- Compare each new actual quarter against the prior period's forecast for that quarter
- Decompose variance by driver (customer count miss vs ARPU miss vs opex overrun) — not a single aggregate delta
- Track which drivers are systematically mis-forecast over time — demonstrates the model is diagnostic, not static

## Phase 5 — Output Layer
- Streamlit dashboard: forecast vs actual by period, variance waterfall by driver, scenario comparison view
- Auto-generated plain-English narrative summary per period ("why we missed/beat, which driver caused it")

## Phase 6 — Validation & Portfolio Story
- Backtest: generate a forecast using only data through a past quarter, compare against the real actual that followed, confirm variance decomposition correctly attributes the gap
- Write up methodology and findings as portfolio narrative, same treatment as the credit-risk-analysis project

---

## Tech Stack
- **Ingestion:** Python (requests) + SEC EDGAR Company Facts API
- **Storage/query:** DuckDB
- **Modeling:** Python (Pandas, NumPy) for driver logic; iterative loop for statement circularity
- **Frontend:** Streamlit
- **Charts:** Plotly
- **Version control:** GitHub

## Data Sources
- EDGAR company filings: https://www.sec.gov/cgi-bin/browse-edgar
- EDGAR API docs: https://www.sec.gov/edgar/sec-api-documentation
- Company Facts API (this project): https://data.sec.gov/api/xbrl/companyfacts/CIK0001404655.json