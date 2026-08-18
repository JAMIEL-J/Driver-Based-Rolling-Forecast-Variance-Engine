# Phase 3 — Rolling Forecast Engine: Confirmation

Status: DONE (2026-08-18), re-validated after review (2026-08-18)

## What Phase 3 adds

A rolling forecast engine (`src/fpa/rolling.py`) that re-runs the full driver
model from any historical vantage point: given an **as-of date**, it uses
only data available up to that quarter and projects the next 4 quarters
across all 11 scenarios. The outputs (`data/processed/rolling_forecasts.csv`,
9,504 rows, long format) are the fuel for Phase 4's variance decomposition.

## Design

- `run_forecast(as_of)` — trends estimated on data <= as_of (EWMA net adds,
  flat-mean ASRPC growth, EWMA opex ratios, tax rule), then the driver
  cascade: customers → ASRPC → subscription revenue (validated identity
  formula) → services → total revenue → opex → net income.
- 18 vantage points: 2022-03-31 → 2026-06-30 (all quarters in the window
  with enough history for trends).
- 11 scenarios per vantage: base, slowdown_persists, reversion_to_trend,
  4 net-adds bands (±750/±1,500), 4 ASRPC-growth bands (±0.15/±0.30pp).
- Forecast periods are true quarter ends (day 30 for Jun/Sep, 31 for
  Mar/Dec) — fixed a day-30 bug that mislabeled Mar/Dec forecast quarters.
- `load_actuals(con, as_of=None)` in drivers.py is now cutoff-aware
  (None = full history, back-compatible).

## Validation — multi-vantage accuracy check (replaces the single spot check)

Review finding: the original "spot check" gate rested on ONE vantage point
(2025-12-31 → 2026-06-30). Replaced with a 5-vantage validation
(`scripts/validate_rolling.py`): 2022-Q3, 2023-Q3, 2024-Q3, 2025-Q2,
2025-Q4, each comparing the forecast's first quarter against the actual
that followed.

**GATE A (predefined before running: mean abs % error of 1Q-ahead
customers/ASRPC/revenue across vantages ≤ 3.0%):**

| metric    | mean abs err (5 vantages) | verdict |
|-----------|---------------------------|---------|
| customers | 0.47%                     | PASS    |
| ASRPC     | 1.51%                     | PASS    |
| revenue   | 1.23%                     | PASS    |

Per-vantage 1Q-ahead errors (%): customers −0.4/−1.1/+0.3/−0.3/−0.2;
ASRPC +1.6/+2.0/−1.3/−2.1/+0.5; revenue +1.4/+1.1/−1.3/−2.3/+0.4.
The revenue drivers are genuinely accurate — the original single spot
check was representative, now proven across spread-out vantages.

## Opex method — EWMA adopted, with the full distribution on the table

Review finding: opex ratios were still on a flat trailing-4 mean — the same
regime-shift-hiding pattern that moved net adds off the flat mean — while
margin went from loss-adjacent ~0.2% to 4.75% actual in two quarters.
Applied the same treatment (EWMA λ=0.5 over full history) to opex ratios,
services %, and net interest, and tested both methods head-to-head.

**GATE B (predefined before running: adopt the method with lower mean abs
% error on operating income + net income across the 5 vantages):**
flat 115.9% vs EWMA 113.8% → EWMA wins the predefined rule, but by a small
margin — the aggregate alone is NOT the justification. The honest picture
is the per-vantage distribution, which is mixed:

| vantage | op_inc flat → ewma (% err) | net_inc flat → ewma (% err) |
|---|---|---|
| 2022-09-30 | +318.5 → +393.3 [flat better] | +54.9 → +74.2 [flat better] |
| 2023-09-30 | +13.3 → +26.6 [flat better]  | −50.4 → −45.0 [ewma better] |
| 2024-09-30 | +88.7 → +62.0 [ewma better] | −121.0 → −72.3 [ewma better] |
| 2025-06-30 | −268.6 → −308.0 [flat better] | −96.4 → −116.0 [flat better] |
| 2025-12-31 | −88.5 → −19.7 [ewma better] | −58.7 → −21.2 [ewma better] |
| mean abs | 155.5% → 161.9% | 76.3% → **65.7%** |

Reading the distribution, not just the aggregate:
- **net income** (the line Phase 4 decomposes): EWMA better on 3/5 vantages
  and on the aggregate (−13.9% relative), including **both vantages inside
  the current margin-recovery regime** (2024-09, 2025-12) — which is the
  regime the live 2026-Q3→ forecast is made in.
- **EWMA is worse on two vantages with a shared failure mode**: 2022-09
  (most recent quarter 2022-Q2 had a one-off opex spike) and 2025-06 (most
  recent quarter 2025-Q2 was a loss quarter right before the recovery).
  EWMA over-anchors on a one-off recent quarter. Documented limitation,
  not hidden; the loss-quarter case is exactly what the
  `slowdown_persists` scenario machinery carries.
- **operating income % error is noise near zero crossings** (2022-12-31
  actual op income was −407; errors of ±300% are divisions by tiny
  denominators). It moved against EWMA (155.5→161.9), which is why the
  combined metric barely budged — the op_inc noise masked the net-income
  improvement. Net income, not the combined metric, is the decision
  evidence.

Decision: **EWMA adopted** — per the predefined rule, with the
justification anchored on the meaningful line (net income: 65.7% vs 76.3%,
wins 3/5 including both current-regime vantages), the failure mode
documented, and flat-mean retained as a code path (`ratio_method='mean'`)
for sensitivity work. The originally reported "decisive case" framing was
cherry-picked — the 2025-12-31 vantage is the best single example, not the
whole story.

**Revenue impact of the opex-method change (the "12%" question):** the
customer/ASRPC/subscription cascade is **byte-identical** between methods
(customers 315,161→341,306, ASRPC 11,926→12,313, sub_rev 926,671→1,037,185
in both). Total revenue moved **−472 to −529 $K/quarter (−0.05%)**, 100%
of it services-mix reallocation (services % 2.09%→2.04% under EWMA —
services has been declining as a share of revenue, so EWMA weights the
recent quarters lower). The "945.96M → 1,058.77M" figure is the forecast
horizon's own growth (2026-Q3 → 2027-Q2, +11.9%), which existed
identically before the fix (946.43M → 1,059.30M); it was misread as a
before→after change. No revenue line moved outside the scoped variables.

## Tax rate across vantage points (data-quantity limit, by design)

The ±10pp rule is applied from every vantage; the sample grows as
profitability history grows (profitability history traced and corrected in
PHASE2_CONFIRMATION.md — brief 2024-Q3/Q4 window, losses 2025-Q1/Q2,
sustained profitability from 2025-Q3):

- as-of 2026-06-30: 4 profitable quarters, 1 excluded → **17.2%**
  (3 effective data points — thin, documented in PHASE2_CONFIRMATION.md)
- as-of 2025-12-31: 4 profitable quarters (2024-Q3/Q4, 2025-Q3/Q4), median
  31.25% after outlier exclusion (11.3% and 50.6% both flagged) — wider
  uncertainty, as expected early in the profitability regime
- as-of < 2025-09-30: 0 profitable quarters in window → fallback 21.0%
  (US statutory, documented default; model flags "THIN" in `tax_method`)

The tax method string always carries the sample size and the THIN flag, so
no forecast can present 17.2% (or any rate) as more solid than its
underlying data points support.

## Phase 4 error-magnitude caveat (written down now, not discovered mid-decomposition)

Net-income forecast error is still large: mean abs err 65.7% (EWMA) / 76.3%
(flat) on 1Q-ahead across the 5 vantages, ~114% on the combined
op_inc+net_inc metric. Phase 4 will decompose the gap in $ terms, but
"attributable" is not "small" — the decomposition will inherit this noise.
**Phase 4 variance-attribution results must be presented as directional
(sign, ordering, rough magnitude of driver contributions), not precise**:
a $ attribution table with the confidence of a ±1% model would be exactly
the fabricated-precision failure this project set out to avoid. Every
attribution figure in Phase 4 carries the underlying forecast's error
magnitude alongside it (per-vantage mean abs err at that horizon), and
driver contributions closer than the noise floor (defined below) are
reported as "indistinguishable from noise", not ranked.

## Noise floor — pinned now, before Phase 4 exists (not a judgment call later)

"Indistinguishable from noise" is a **mechanical threshold**, derived from
validation data and fixed in `data/processed/forecast_error_metrics.json`
(regenerated only by re-running scripts/validate_rolling.py — which re-pins
it before any Phase 4 output can be produced):

| horizon | revenue mean abs err | net income mean abs err |
|---|---|---|
| 1Q-ahead | 1.23% | 65.73% |
| 2Q-ahead | 1.19% | 122.87% |
| 3Q-ahead | 2.15% | 76.56% |
| 4Q-ahead | 2.89% | 334.09% |

**Rule (applies to every Phase 4 decomposition):**

1. **Floor per quarter:** for the decomposition of quarter Q against the
   forecast made h quarters earlier, `floor(M, Q, h) = E[M][h] ×
   |forecast_M(Q)|` where E[M][h] is the pinned table above and M is the
   metric line being decomposed (revenue → revenue floor, net income →
   net income floor).
2. **Below the floor:** a driver contribution c with |c| < floor is
   "indistinguishable from noise". It is reported with sign and magnitude
   but **excluded from rankings**, and cannot be used in the locked
   question's answer.
3. **Statistically tied:** if two drivers both clear the floor but
   |c₁ − c₂| < 0.5 × floor, they are "statistically tied" — listed
   together, not ranked.
4. **Operating income:** no % attribution and no ranking, ever (near-zero
   crossings make % error meaningless; E = 161.9% is noise, not signal).
   Op-income decomposition is reported in $ only, with the error band
   stated.
5. The locked-question answer ("which driver carries the highest forecast
   risk into 2026-Q3 → 2027-Q2") is asserted only if the winning driver
   clears its floor **and** beats the runner-up per rule 3. Otherwise the
   answer is "indistinguishable from noise" — which is itself a valid,
   reportable answer.

These numbers were computed on 2026-08-18 from the same 5 vantages used for
Gate A/B, before any Phase 4 code or output existed. They are not
re-derived, re-fit, or re-chosen after Phase 4 results are in.

## Gates

| check | result |
|-------|--------|
| Rolling engine runs from every vantage, 2022-Q1 → 2026-Q2 | PASS (18/18) |
| Forecast periods are true quarter ends | PASS (fixed day-30 bug) |
| No duplicate (as_of, scenario, period_end, metric) keys | PASS (0 dups) |
| Gate A: 1Q-ahead driver accuracy across 5 vantages ≤ 3% | PASS (0.47/1.51/1.23%) |
| Gate B: opex method chosen by predefined head-to-head | PASS (EWMA wins predefined rule; distribution mixed — wins net_inc 3/5 incl. both current-regime vantages, loses 2/5 on one-off-recent-quarter vantages; documented in section above) |
| Net-income miss explained | **DEFERRED to Phase 4** — not a pass. The residual miss (1Q-ahead −21.2%, 2Q-ahead −39.3% at the 2025-12-31 vantage) is attributed to margin-recovery timing, but the attribution evidence does not exist until Phase 4 decomposes it in $ terms. This gate re-opens in Phase 4. → **RESOLVED in Phase 4: PASS (directional)** — see PHASE4_CONFIRMATION.md. |
| Phase 4 framing | Directional-only for net-income attribution; noise floor pinned in forecast_error_metrics.json (rule above) |

## Phase 4 input

`rolling_forecasts.csv` is keyed by (as_of, scenario, period_end) so the
decomposition can attribute each realized quarter's gap to:
1. customer-count miss (net-adds trend error)
2. ASRPC miss (pricing/expansion error)
3. revenue mix / services miss
4. opex-ratio miss (margin recovery timing)
5. tax-rate miss (regime sample error)