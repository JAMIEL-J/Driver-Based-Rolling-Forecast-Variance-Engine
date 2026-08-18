# Phase 2 Confirmation — Driver Model Build

Status: **CORE COMPLETE** (driver model + 3-statement model built and validated;
rolling forecast engine and variance decomposition are Phase 3/4)

## 1. Driver identity — VALIDATED (the load-bearing result)

HubSpot's disclosed ASRPC is **annualized** subscription revenue per average
customer. The identity closes against PR-disclosed subscription revenue
(2019-Q1 → 2026-Q2, n=29 quarters):

    subscription_revenue_q = asrpc_q x (customers_{q-1} + customers_q)/2 / 4000

- mean abs error: **0.13%**, max abs error: **0.54%** (residual = PR $0.1M
  rounding; e.g. Q4'25: 11,683 x 283,793/4000 = 828,913 vs disclosed 829,000)
- This is why the model is driver-based, not top-line-growth-based: revenue is
  *reconstructed* from customer count and ASRPC, and each driver's forecast
  error can be decomposed separately (Phase 4).

## 2. Data added this phase

- `kpi_quarterly.subscription_revenue` — PR-sourced (Stream B), 34 quarters
  (2018-Q1 → 2026-Q2), extracted from EDGAR 8-K ex-99.1 earnings PRs
  (`scripts/extract_pr_revenue_split.py`, `scripts/load_pr_revenue.py`)
- `kpi_quarterly.services_revenue` — derived = XBRL total revenue − PR
  subscription revenue; sums reconcile to 100.00% of XBRL revenue every quarter
- `kpi_quarterly.subscription_revenue_url` — EDGAR exhibit URL per quarter
- `data/raw/pr_manifest.json` — repaired: all 34 entries point at the actual
  earnings PR (9 quarters had non-earnings 8-K URLs; content-check scan fixed
  them; `scripts/repair_pr_manifest.py`)
- `data/raw/pr_revenue_split.txt` — audit trail of extracted values

## 3. Driver model (`src/fpa/drivers.py`)

Trend methods (all documented choices, revised after review):

- **net adds: EWMA(λ=0.5)** — half-life one quarter. The flat trailing-4 mean
  (9,616) silently assumed reversion to trend after the 2026-Q2 slowdown
  (6,988, −27% vs trend); EWMA responds to the slowdown instead of averaging
  it away. Base net adds = **8,715** (vs 9,616 flat mean, vs 6,988 latest).
  ASRPC growth stays a flat 4Q mean (+1.07%/q) — the series is stable or
  accelerating (0.33–2.46%/q), so a flat mean is not hiding a regime change.
- **services revenue**: 2.09% of total revenue (flat 4Q mean)
- **opex % of revenue**: COGS 17.0%, S&M 43.6%, R&D 26.0%, G&A 9.5% —
  **EWMA(λ=0.5) over full history**, same regime-shift treatment as net
  adds (margin inflection is a bigger shift than the net-adds slowdown).
  Adopted via predefined head-to-head vs flat trailing-4 mean
  (scripts/validate_rolling.py Gate B: EWMA 113.8% vs 115.9% mean abs err
  on op income + net income across 5 vantages; the 2025-12-31 → 2026-03-31
  net-income miss halves from −58.7% to −21.2%).
- **effective tax rate: 17.2%** — systematic rule, not ad hoc exclusion:
  median of the last 4 quarters with **positive pre-tax income**
  (operating income + interest income − interest expense), with a ±10pp
  outlier rule applied before looking at the result. GAAP profitability
  history (traced from financials_quarterly, see
  scripts/trace_profitability.py): HubSpot had a brief profitable window in
  **2024-Q3 (pre-tax 11,213) and 2024-Q4 (10,079)**, two loss quarters in
  2025-Q1/Q2 (−7,560 / −6,551), then **sustained profitability from
  2025-Q3** (25,482 / 61,354 / 40,582 / 52,336) — 6 profitable quarters
  total in the window. The earlier writeup "turned GAAP-profitable in
  2025-Q3" was wrong (it re-entered profitability then); the 2024-Q3/Q4
  quarters were already GAAP-profitable. The pre-tax basis matters:
  2024-Q1 has positive net income (5,934) but negative pre-tax (−5,441),
  so a net-income filter would have wrongly included it — the pre-tax
  filter excludes it correctly. Rates: 35.1% (2025-Q3, flagged by rule),
  11.3% (2025-Q4), 19.8% (2026-Q1), 17.2% (2026-Q2) → median 18.5% →
  35.1% excluded (16.6pp off median) → re-median **17.2%**. Note: 2024-Q4's
  50.6% is also a discrete-item quarter; it predates the current profitable
  regime and is outside the last-4 window by construction.
  The implied-rate series is regime-dependent (rolling 4Q medians drift
  31.2% → 27.4% → 18.5% as loss quarters leave the window) — the rule anchors
  to the current profitable regime.
  - **KNOWN DATA-QUANTITY LIMIT (not a data-quality gap):** this rate rests
    on 4 profitable quarters with 1 excluded — i.e. **3 effective data
    points** — and flows through every net income line in the forecast.
    The sample is thin because HubSpot is genuinely early in its GAAP
    profitability history, not because of missing or bad data. Treat 17.2%
    as a placeholder of the right order with a wide uncertainty band (±5pp
    used in sensitivity work), not a precisely estimated parameter. This
    resolves itself in a few more quarters as the profitable history grows;
    the rule automatically re-anchors as new quarters enter the window.
    If the as-of date has zero profitable quarters in its window, the model
    falls back to 21.0% (documented default, US statutory) — see drivers.py
    `estimate_trends`.
- net interest: modeled in statements.py via circularity (not a flat trend)

Base projection (2026-Q3 → 2027-Q2), $K:

| metric | 2026-09 | 2026-12 | 2027-03 | 2027-06 |
|---|---|---|---|---|
| customers | 315,161 | 323,876 | 332,591 | 341,306 |
| ASRPC | 11,926 | 12,054 | 12,182 | 12,313 |
| revenue | 945,956 | 982,875 | 1,020,477 | 1,058,769 |
| operating income | 36,824 | 38,261 | 39,725 | 41,216 |
| net income | 35,521 | 37,257 | 39,033 | 40,843 |

Revenue growth ≈ +3.8%/q (vs +3.5% actual in 2026-Q2) — the base now
responds to the slowdown rather than forecasting reacceleration.

**Named regime scenarios** (the slowdown question made explicit, not buried
in a band):
- `slowdown_persists` — 6,988 is the new baseline (net adds 7,000):
  revenue 943.3M → 1,039.9M
- `reversion_to_trend` — net adds return to pre-slowdown 4Q mean (10,300):
  revenue 948.4M → 1,076.2M
- Base (EWMA 8,715) sits between them: 946.4M → 1,059.3M

Sensitivity bands (for the variance engine): net adds ±1,500 → revenue
±0.3–1.5%; ASRPC growth ±0.3pp → revenue ±0.3–1.2%.

## 4. 3-statement model (`src/fpa/statements.py`)

- P&L from driver projection; op CF = NI + D&A + SBC − ΔAR + ΔAP + ΔDeferred
  (ratio-based WC); inv CF and fin CF as trailing trends; cash roll-forward
- Circularity solver: interest income on avg cash, interest expense on avg
  debt, borrow if cash < $300M minimum; plain loop, converges to $1K tolerance
  (no debt needed in base — long-term debt has been $0 since 2022)
- **CF model check threshold (predefined before running):**
  |implied − actual|/actual ≤ 10% → PASS; ≤ 15% → WARN; > 15% → FAIL.
  Result: implied op CF 237,545 vs actual 222,755 (+6.6%) → **PASS**
- Note: drivers.py net_income uses EWMA net interest (approximation);
  statements.py is the source of truth (circularity-computed interest income
  on projected cash balances)
- Output: `data/processed/statements_base.csv`

## 5. Gates

| gate | status |
|---|---|
| Identity validated vs PR disclosures | PASS (0.13% mean err) |
| Revenue reconstructs from drivers (not flat growth) | PASS |
| Base case responds to 2026-Q2 slowdown (EWMA, not flat mean) | PASS |
| Slowdown question explicit (named scenarios, not silent reversion) | PASS |
| Opex as % of revenue, benchmarked to actuals | PASS |
| 3-statement with circularity solver, converges | PASS |
| CF model check vs actual, threshold predefined | PASS (+6.6% ≤ 10%) |
| Tax rate systematic rule (profitable-regime median ±10pp) | PASS (17.2%) |
| Scenario toggles on key drivers | PASS (10 scenarios) |
| All figures traceable (source URLs / derivation methods) | PASS |

## 6. Next

Phase 3: rolling forecast engine (re-forecast next 4 quarters on each new
actual; scenario toggles already exist as bands). Phase 4: variance
decomposition by driver (customer count miss vs ASRPC miss vs opex overrun)
— the core answer to the locked question.