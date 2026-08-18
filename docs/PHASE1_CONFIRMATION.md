# Phase 1 Confirmation — Data Ingestion & Validation

Status: **COMPLETE** · Date: 2026-08-17 · Company: HubSpot, Inc. (CIK 1404655)

## What was built

| Artifact | Location | Notes |
|---|---|---|
| DuckDB database | `data/processed/fpa.duckdb` | 4 tables, 30 periods |
| Stream A ingestion | `src/fpa/ingest.py` | XBRL → DuckDB with provenance |
| Schema | `src/fpa/schema.py` | `financials_quarterly`, `financials_meta`, `kpi_quarterly`, `derived_metrics` |
| Stream B fetcher | `scripts/fetch_kpi_prs.py` | 30 earnings releases → `data/raw/kpi_extract_raw.txt` (audit trail) |
| Stream B loader | `scripts/load_kpis.py` | compiled KPIs → `kpi_quarterly` |
| Verification | `scripts/verify_ingest.py`, `scripts/verify_q4_crosscheck.py`, `scripts/verify_q4_2025_crosscheck.py` | spot-check + two Q4 cross-checks |
| Transcript extraction | `scripts/extract_all_transcripts.py`, `scripts/list_transcript_urls.py` | 26 earnings-call transcripts → `data/raw/transcripts/` |
| Retention loader | `scripts/load_retention_kpis.py` | NRR + dollar retention → `kpi_quarterly` (transcript source) |
| Transcript verification | `scripts/verify_transcript_kpis.py` | call-stated KPIs vs DB (19/19 PASS) |

## Stream A results (SEC Company Facts API)

- **30 consecutive quarters** (2019-Q1 → 2026-Q2), zero NULL revenue rows.
- **177 derived cells**, all `ytd_difference` (cash flow / D&A / SBC are tagged
  YTD-only in XBRL; quarterly = YTD(period) − YTD(prev quarter end)). Every
  derived cell carries `source='derived'` + `derivation_method` in
  `financials_meta` (constraint #3).
- **Unit consistency asserted** for all 29 tags (all USD; EPS USD/shares) — no
  scale drift (constraint #5).
- **Tag fallback chains** resolved the historical tag changes:
  - `CostOfRevenue` → `CostOfGoodsAndServicesSold` (post-ASC 606)
  - `EarningsPerShareDiluted` → `EarningsPerShareBasicAndDiluted` (pre-2020)
  - `InterestExpense` → `InterestExpenseNonoperating` (2024-Q3+)

### Spot-check vs primary sources — 24/24 PASS (on DuckDB)

4 quarters × 6 columns, ground truth from earnings releases and the restating
10-Q (Q3 2024). Includes the restated 2023-Q3 figures (GP 471,917K, NI −3,577K,
OI −18,556K, equity 1,199,384K) and the 2026-Q2 trap (net income 43,338K, not
43,319K operating income). Cash-flow rows verified against 10-Q YTD statements
(PR figures round to 0.1M: 60,063K → "$60.1M", 222,755K → "$222.8M").

### Derived Q4 cross-checks — exact match (two independent Q4s)

- **2021-Q4**: revenue derived via YTD differencing = **369,309K**, identical to
  the Q4 2021 earnings release table. Quarterly sum 1,300,657K ≈ annual
  1,300,658K (±1K PR rounding).
- **2025-Q4**: DB quarterly value = **846,746K** vs PR "$846.7M" (diff 46K,
  tol 200K); Q1–Q4 2025 sum = **3,131,267K** vs PR "$3.13 billion" (diff
  1,267K, tol 5,000K); customers 288,706 exact; ASRPC $11,683 exact. This
  confirms the YTD-differencing method on a second, independent quarter and
  confirms the DB stores quarterly (not YTD) values.

## Stream B results (manual KPI compilation)

- **30/30 quarters** of customer count + ASRPC, each with a source URL
  (constraint #2). Cross-validated against Phase 0 ground truth: 60,814/$9,811
  (Q1'19), 158,905/$11,233 (Q3'22), 306,446/$11,800 (Q2'26) — all match.
- `net_new_customers` derived as period-over-period customer difference
  (`derived_metrics`, method `customer_count_difference`).
- Series sanity: customers strictly increasing 60,814 → 306,446; ASRPC dips in
  2020 (COVID) and 2024–2025 (downmarket mix) — consistent with disclosures.

### Retention series (Stream B extension — earnings-call transcripts)

The reviewer-mandated check found that **call transcripts are a citable public
source** for retention metrics that PRs never disclose (verified: full-text
search of all 30 PRs and the Q4 2025 SEC exhibit found no NRR / dollar
retention language). 26 transcripts (2020-Q1 → 2026-Q2) were extracted from
`ir.hubspot.com/financials/quarterly-results` into `data/raw/transcripts/`,
with matched KPI sentences in `data/raw/transcript_kpi_extract.txt`.

Loaded into `kpi_quarterly` (each row carries `retention_source_url`):

- **NRR** (exact where disclosed): 90 (Q2'20) → 109 (Q3'22) → 107 (Q4'22) →
  104 (Q1'23) → 103 (Q2'23) → 101 (Q1'24) → 102 (Q2'24–Q3'24) → 104 (Q4'24) →
  102 (Q1'25) → 103 (Q2'25–Q3'25) → 105 (Q4'25) → 103 (Q1'26) → 102 (Q2'26).
  Qualitative quarters (2020-Q3–2022-Q2 "above 110", 2023-Q3–Q4 "flat") left
  NULL with language preserved in the extract log.
- **Customer dollar retention**: "high 80s" band, interpreted as **86–89**,
  applied 2021-Q1 → 2026-Q2. Explicitly stated every quarter from 2022-Q2
  ("gross retention remained really solid in the high 80s, which is the range
  that we've been talking about for a year or two now" — Q2'22 call); anchored
  back to 2021 by that statement plus "customer dollar retention ... moved up
  pretty meaningfully over the last 12 to 18 months" (Q4'21 call). 2020 left
  NULL (COVID disruption, pre-band).

### Transcript KPI cross-check — 19/19 PASS

Call-stated customers / net adds / ASRPC for 19 quarters (2021-Q4 → 2026-Q2)
checked against the PR-derived DB series with floor-language tolerances
("over X" + rounding). All 19 PASS — the two independent disclosure channels
(PRs and calls) agree, including the 2026-Q2 trap quarter (306,446 customers,
6,988 net adds, $11,800 ASRPC).

## Documented gaps (not hidden, not fabricated)

1. **Noncurrent convertible notes 2022+** (`long_term_debt` NULL from
   2022-03-31): HubSpot tags these with a custom `hubs:ConvertibleSeniorNotesNetOfCurrentPortion`
   extension that the Company Facts API does not return (verified: no `hubs:`
   tags in the API payload; tag confirmed in the Q3 2022 10-Q XBRL). The Phase 2
   3-statement model must treat post-2021 noncurrent debt as flat or pull it
   from 10-Q balance sheets manually.
2. **Count churn is unobservable**: gross customer additions are never
   disclosed (PRs or calls). `net_new_customers` is the only customer-flow
   metric available. **DECISION (user, 2026-08-18): Path (a)** — the driver
   decomposition uses **net customer volume** as the customer-count driver
   (customers = prior customers + net adds), per SKILL.md §2: no synthetic
   gross-churn line. Retention quality (NRR, dollar-retention band 86–89) is
   carried as a **separate driver in its own right** — a risk/context input,
   not a churn substitute. The 11–14% dollar-churn band implied by
   100% − dollar retention remains available as a sensitivity input, flagged
   as derived (GEMINI.md constraint #3), but is not a model driver.

## Phase 1 gate (from plan)

| Criterion | Result |
|---|---|
| 12+ consecutive validated quarters | ✅ 30 quarters |
| Spot-check green on DuckDB | ✅ 24/24 |
| All sources non-null | ✅ Stream A (except documented debt gap); Stream B 30/30 + retention 26/26 |
| Provenance for every derived cell | ✅ 177 cells, all with method + filing |
| Retention source contradiction resolved | ✅ transcripts are the citable source; series loaded with URLs |
| Second derived Q4 cross-check | ✅ 2025-Q4 PASS (46K diff vs PR) |
| Transcript KPI cross-check | ✅ 19/19 PASS |

## Reproducibility

```
python src/fpa/ingest.py          # Stream A (reloads from cached API JSON)
python scripts/load_kpis.py       # Stream B
python scripts/load_retention_kpis.py  # retention series (transcripts)
python scripts/verify_ingest.py   # spot-check (exit 0 = pass)
python scripts/verify_q4_crosscheck.py
python scripts/verify_q4_2025_crosscheck.py
python scripts/verify_transcript_kpis.py
```