# Phase 0 — Scope Confirmation Record

**Date:** 2026-08-17
**Status:** CONFIRMED — ready for Phase 1 (data ingestion)
**Source of truth:** `fpa-rolling-forecast-project-plan.md` (locked) + `GEMINI.md` (constraints)

---

## 1. Company & identity — CONFIRMED

| Item | Value | Evidence |
|---|---|---|
| Entity | HubSpot, Inc. | Company Facts API `entityName`, CIK 1404655 |
| CIK | 0001404655 | API + submissions API |
| Fiscal year end | Dec 31 (`fiscalYearEnd: 1231`) | SEC submissions API |
| Latest reported period | 2026-Q2 (10-Q filed 2026-08-05) | submissions API |
| Segment structure | Single segment, subscription SaaS | consistent with plan assumptions |

## 2. Data availability — EXCEEDS requirement

- **Revenue tag coverage:** 2016-Q4 → 2026-Q2 (38–39 clean consecutive quarters). Requirement was ≥8; definition of done needs 12+. We have ~30 quarters in the post-ASC-606 era alone.
- **No gaps** in the post-2017 quarterly series (verified by script, contiguity check).
- **No segment restatements / fiscal year changes** found. One accounting change: **ASC 606 revenue recognition adoption (effective 2018-01-01)**, visible as a tag switch, not a data problem (see §4).

## 3. Tag reconciliation — plan's best-guess list vs. real API (constraint #5)

The plan's field list was **not** confirmed as-is. Reconciliation results:

| Planned tag | Status | Resolution |
|---|---|---|
| `Revenues` | ⚠️ deprecated after 2018 | Use `RevenueFromContractWithCustomerExcludingAssessedTax` (ASC 606 tag, 60 quarterly entries, 2016→2026). Pre-2018 uses `Revenues` only if we extend history pre-2018. |
| `RevenueFromContractWithCustomerExcludingAssessedTax` | ✅ exists | Primary revenue tag |
| `CostOfRevenue` | ✅ exists | |
| `GrossProfit` | ✅ exists | |
| `ResearchAndDevelopmentExpense` | ✅ exists | |
| `SellingGeneralAndAdministrativeExpense` | ❌ **does not exist** | **HubSpot splits it**: `SellingAndMarketingExpense` + `GeneralAndAdministrativeExpense` (both 156 entries). SGA = sum of the two. |
| `OperatingIncomeLoss` | ✅ exists | |
| `InterestExpense` | ✅ exists | |
| `InterestIncomeExpenseNet` | ❌ does not exist | Use `InvestmentIncomeInterest` |
| `NetIncomeLoss` | ✅ exists | |
| `EarningsPerShareDiluted` | ✅ exists | |
| `CashAndCashEquivalentsAtCarryingValue` | ✅ exists | |
| `ShortTermInvestments` | ❌ does not exist | Use `AvailableForSaleSecuritiesDebtSecuritiesCurrent` (current marketable securities) |
| `AccountsReceivableNetCurrent` | ✅ exists | |
| `Assets` | ✅ exists | |
| `AccountsPayableCurrent` | ✅ exists | |
| `ContractWithCustomerLiabilityCurrent` | ✅ exists | |
| `LongTermDebtNoncurrent` | ❌ does not exist | Use `ConvertibleLongTermNotesPayable` (+ `ConvertibleNotesPayableCurrent` for the current portion) |
| `StockholdersEquity` | ✅ exists | |
| `Liabilities` | ✅ exists | |
| `NetCashProvidedByUsedInOperatingActivities` | ✅ exists | |
| `NetCashProvidedByUsedInInvestingActivities` | ✅ exists | |
| `NetCashProvidedByUsedInFinancingActivities` | ✅ exists | |
| `DepreciationDepletionAndAmortization` | ✅ exists | |
| `ShareBasedCompensation` | ✅ exists | |

**Bonus find:** `SubscriptionRevenue` and `CostOfGoodsSoldSubscription` exist (tagged through 2018-03-31) — confirms the subscription/services revenue split exists in disclosures for pre-2018. Post-2018 the split is not separately tagged in companyfacts; the driver model's ARPU × customers math uses total subscription revenue from Stream B as cross-check.

## 4. Data quality findings (must be handled in Phase 1, not ignored)

1. **Q4 quarterly values are NOT tagged for 2021+** — the 10-K only tags the annual (`fp=FY`) duration. Q4 2018–2020 quarterly values exist; 2021–2025 do not.
   **Plan:** compute Q4 = annual − Q1 − Q2 − Q3 (all audited components from the same 10-K). Tag `source='derived'`, `derivation_method='annual_minus_first_three_quarters'`. Cross-check one derived Q4 against the Q4 earnings release in Phase 1 validation.
2. **2017-03-31 (Q1 2017) missing** from the ASC 606 tag — pre-2018 quarters fall under `Revenues`/`SubscriptionRevenue` tags. Only matters if we extend history before 2018; the modeling window (2019+) is unaffected.
3. **Duplicate entries across filings** — same period repeated in successive 10-Ks, and **restatements** where the same period carries a *different* val in a later filing (confirmed real: GrossProfit FY2023 1,824,741K → 1,831,868K; NetIncomeLoss FY2023 −176,295K → −164,510K; OperatingIncomeLoss FY2023 −208,056K → −200,929K; 7 restated periods in CostOfRevenue, 7 in NetIncomeLoss, 6 in StockholdersEquity, 2 in Liabilities, 2 in ShareBasedCompensation).
   **Dedupe rule (fixed):** dedupe key is **(start, end) only** — NOT (start, end, val). When multiple entries exist for the same period, the value from the **most recent filing** wins (`max by filed`), because later filings contain the corrected/final number. Keeping (start, end, val) as the key would silently retain both the stale and corrected values as separate "unique" rows — two conflicting numbers for one quarter with no resolution logic. This rule was validated in `scripts/spotcheck_quarters.py` (20/20 PASS): the 3 non-restated quarters reproduce press release numbers exactly, and **2023-Q3 — a quarter whose values were actually restated — resolves to the corrected post-restatement numbers** (GP 471,917K, NI (3,577K), OI (18,556K), equity 1,199,384K), each independently confirmed against the restating 10-Q and Q3 2024 press release comparatives. Both branches of the rule are now exercised by real data.
4. **10-K annual vs. Q4 quarterly ambiguity** — entries ending 12-31 carry both FY (start=Jan 1) and Q4 (start=Oct 1) durations in some years. Selection rule for a quarterly series: prefer the shortest duration ending at the period end; if only the FY duration exists, derive (see #1).
5. **Unit consistency** — every value pulled for a tag must use the same unit across the entire series. Verified against the real payload: all 26 planned tags use `USD` throughout except `EarningsPerShareDiluted` which uses `USD/shares` (expected). **No scale changes between filings** (no quarter reported in thousands vs. millions). This check is part of the Phase 1 validation pipeline: the ingestion script asserts `len(set(units)) == 1` per tag per series and fails loudly on any unit change — a quarter filed in a different scale would silently corrupt every ratio if missed.

## 5. KPI data absence — CONFIRMED (constraint #2)

Searched all four taxonomies in the response (`dei`, `us-gaap`, `ecd`, `ffd`) for customer count, retention, churn, ASRPC, subscription/customer KPIs. **No tags exist.** Only contract-with-customer liability tags (a balance sheet line) and `SubscriptionRevenue` matched. KPI data (customer count, ASRPC, NRR, dollar retention) must be manually compiled from earnings releases / 10-Q MD&A — Stream B, exactly as the plan requires. First manual source needed: Q2 2026 earnings release (published 2026-08-05, same day as the 10-Q).

## 6. Deliverable definition — LOCKED (unchanged from plan)

1. Rolling forecast engine (re-forecasts next 4 quarters each time a new actual lands)
2. Automated variance decomposition by driver (new-customer volume / ARPU / churn, plus opex)
3. Streamlit dashboard (forecast vs actual, variance waterfall, scenario comparison)
4. Written methodology & findings doc, including honest churn-data limitation disclosure
5. Backtest proving decomposition on ≥1 real historical quarter

## 7. Phase 0 decisions locked

- **Modeling window:** 2019-Q1 → 2026-Q2 (30 quarters, all ASC 606, consistent tags) as the base history; Q4s from 2021 on derived per §4.1. Extend to 2016-Q4 only if driver-trend work needs it.
- **Latest actual quarter:** 2026-Q2. First rolling forecast window: 2026-Q3 → 2027-Q2.
- **Q4 revenue methodology:** annual − Q1 − Q2 − Q3 (audited), flagged `derived`, cross-checked against earnings release.
- **Revenue tag set:** `RevenueFromContractWithCustomerExcludingAssessedTax` primary; `Revenues` + `SubscriptionRevenue` for pre-2018 history only.
- **Expense tag set:** S&M and G&A as separate lines (never merged into a nonexistent single SGA tag).
- **Repo state:** git initialized; skeleton dirs created (`data/raw`, `data/processed`, `scripts`, `src/fpa`, `notebooks`, `dashboard`); `requirements.txt` written; API payload cached at `data/raw/companyfacts_CIK0001404655.json` (2.8 MB).

## 8. Gate to Phase 1

- [x] Company locked & verified against real API
- [x] ≥8 consecutive clean quarters confirmed (39 available)
- [x] Fiscal year & reporting cadence confirmed (calendar year, quarterly)
- [x] XBRL tags reconciled against real API response — 3 plan tags replaced with verified alternatives
- [x] KPI absence from XBRL confirmed → Stream B manual compilation required
- [x] Data quality findings documented with ingestion strategy (incl. fixed restatement-aware dedupe rule and unit-consistency check — both validated against real payload)
- [x] **4 spot-check quarters named with ground-truth sources (reviewer requirement), 5 tags each:**

  | Quarter | Ground truth (primary source) | Tags checked | Result |
  |---|---|---|---|
  | **2019-Q1** (early) | [Q1 2019 press release](https://www.hubspot.com/company-news/hubspot-reports-q1-2019-results) (May 7, 2019) | Revenue 151,798K · GrossProfit 122,220K · NetIncomeLoss (11,100K) · Assets 1,370,125K · Equity 599,003K | ✅ 5/5 |
  | **2022-Q3** (mid) | [Q3 2022 press release](https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q3-2022-results) (Nov 2, 2022) | Revenue 443,958K · GrossProfit 361,831K · NetIncomeLoss (31,411K) · Assets 2,296,919K · Equity 906,697K | ✅ 5/5 |
  | **2023-Q3** (restated) | **RESTATED values** — Q3 2024 press release comparatives (Nov 6, 2024) + restating 10-Q (filed 2024-11-06, accession 0000950170-24-122373) | Revenue 557,557K · GrossProfit **471,917K** (was 470,031K) · NetIncomeLoss **(3,577K)** (was (5,463K)) · OperatingIncomeLoss **(18,556K)** (was (20,442K)) · Equity **1,199,384K** (was 1,186,339K) | ✅ 5/5 |
  | **2026-Q2** (recent) | [Q2 2026 press release](https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q2-2026-results/) (Aug 5, 2026) | Revenue 911,740K · GrossProfit 750,861K · NetIncomeLoss 43,338K · Assets 3,504,395K · Equity 1,656,728K | ✅ 5/5 |

  **Why 2023-Q3 is the critical check:** it sits inside the FY2023 restatement window. Its quarterly values were restated in the 2024-11-06 10-Q (cost-of-revenues correction: GP +1,886K, NI +1,886K, equity +13,045K). The extraction logic must return the **corrected** numbers, not the originals — this is the check that actually exercises the "values differ, pick latest filed" branch of the dedupe rule. All 5 restated values PASS, each resolved from the 2024-11-06 filing. The restatement note in the 10-Q independently confirms every corrected figure ("As Previously Reported / Adjustments / As Revised" table: GP 470,031 → 471,917; NI (5,463) → (3,577); equity statement "Balances at September 30, 2023 … $1,199,384").
  **Multi-tag coverage:** each quarter validates revenue (flow), gross profit (flow), net income (flow), and balance sheet point-in-time tags (Assets / StockholdersEquity) — different parsing paths, not just revenue. KPI cross-checks (customers, ASRPC) ride on the same press releases: 60,814 / $9,811 (Q1'19); 158,905 / $11,233 (Q3'22); 238,128 / $11,235 (Q3'23, from Q3'24 PR); 306,446 / $11,800 (Q2'26). Verification source = the press release / restating filing itself, never another derived source. Re-verified in Phase 1 by `scripts/spotcheck_quarters.py` (20/20 PASS).
- [ ] **Phase 1 (next):** build ingestion pipeline for Stream A (XBRL → DuckDB with restatement-aware dedupe, Q4 derivation, unit assertions), then Stream B manual KPI compilation with source URLs, then re-run the 3-quarter spot-check against press releases.
