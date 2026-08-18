# Phase 4 — Variance Analysis: Confirmation

Status: DONE (2026-08-18)

## What Phase 4 adds

`src/fpa/variance.py` — the core FP&A deliverable. For every (as_of, forecast
period) pair in the rolling history where the actual has landed, the gap is
decomposed by driver in $ terms — not a single aggregate delta — and the
per-driver mis-forecast is tracked over time:

- `data/processed/variance_decomposition.csv` — 420 rows, long format
  (as_of, period_end, horizon, line, driver, contribution, % of forecast,
  floor, signal/noise status)
- `data/processed/driver_bias.csv` — MAPE + signed bias per driver
- `scripts/check_variance.py` — reconciliation verifier (every pair must
  sum back to the gap exactly)

## Method (SKILL.md §2 price/volume/mix, §5 MAPE + bias)

Revenue line — three drivers plus a residual, keyed off the validated
identity `sub_rev = asrpc × avg_customers / 4000`:

```
volume   = (actual avg customers − forecast avg customers) × forecast ASRPC / 4000
price    = (actual ASRPC − forecast ASRPC) × actual avg customers / 4000
mix      = services gap due to services-% miss (at actual sub revenue)
residual = second-order services effect (svc% applied to the sub gap)
volume + price + mix + residual == revenue gap      (exact by construction)
```

**Decomposition convention (order-dependence checked, not assumed):** the
formulas are the SKILL.md §2 textbook convention — volume at forecast
price, price at actual volume — which assigns the interaction term
`(Δavg × ΔASRPC)/4000` entirely to price. The interaction term is tiny
(mean $87K/quarter, max $655K vs price's ~$17,000K mean) because both
driver misses are small percentages of their bases, so the convention
choice is immaterial at this scale. Verified: recomputing with the cross
term assigned to volume, or split 50/50, moves the drivers by ±$60K and
leaves the ranking **price > volume > mix unchanged under all three
conventions** (`scripts/check_sensitivity.py`). The locked-question answer
is not an artifact of decomposition order.

Net income line (directional only — noise floor rule 4/5):

```
revenue_effect = revenue gap × (1 − forecast opex ratio)     # revenue accuracy
opex_effect    = actual revenue × (forecast ratio − actual ratio)  # margin timing
interest_effect= net interest miss at forecast tax rate
tax_effect     = actual pre-tax × (forecast rate − actual rate)
sum == net income gap     (exact when actual pre-tax > 0)
```

Loss quarters (actual pre-tax ≤ 0) keep only revenue_effect + opex_effect —
a tax split is meaningless against a negative denominator, and the
forecast's flat-rate model does not model tax benefits (e.g. 2024-Q1 had
positive net income on negative pre-tax).

**Reconciliation gate (predefined: every pair must sum exactly to the gap):**

| line | pairs | worst residual |
|---|---|---|
| revenue | 62 | **$0.00 K** |
| net income (profitable quarters) | 24 | **$0.07 K** (rounding) |

Worked example (as_of 2025-12-31 → 2026-03-31, h=1): forecast revenue
884,084 vs actual 880,995 → gap −3,089.4 = volume +910.0 (customers
299,458 vs 298,840 forecast) + price −4,256.8 (ASRPC 11,722.0 vs 11,779.9)
+ mix −170.9 + residual +428.4. Sums exactly.

## Noise floor applied (pinned, not re-derived)

Every contribution is tested against the floor pinned in
`data/processed/forecast_error_metrics.json` before Phase 4 existed:
`floor(M, Q, h) = E[M][h] × |forecast_M(Q)|` (the JSON stores percentages,
so E is divided by 100 — a 100× floor bug was caught in the first run
before any result was interpreted). Status per rule 2/3: |c| ≥ floor →
"signal" (rankable), below → "noise" (reported, excluded from rankings),
|c₁ − c₂| < 0.5×floor → statistically tied.

**The floor values (the numbers themselves):** E[M][h] is the EWMA
forecast's own mean abs % error per horizon, measured across the 5 spread-
out validation vantages (2022-09-30, 2023-09-30, 2024-09-30, 2025-06-30,
2025-12-31 — the Gate A/B vantages):

| horizon | revenue E | net income E |
|---|---|---|
| 1Q-ahead | 1.23% | 65.73% |
| 2Q-ahead | 1.19% | 122.87% |
| 3Q-ahead | 2.15% | 76.56% |
| 4Q-ahead | 2.89% | 334.09% |

At current scale a 1Q revenue floor is ≈ $11.6M; a 1Q net-income floor is
≈ 0.657 × |forecast NI|. These are mean-abs-error heuristics — a fixed
mechanical rule, not a statistical significance bound (no distributional
assumption), and the floor itself is a threshold around the model's own
average miss, not a p-value.

**Provenance (was it pinned before Phase 4 existed? — yes, verifiable):**
`validate_rolling.py` (which computes E and writes the JSON) last written
16:00:05 on 2026-08-18; `forecast_error_metrics.json` created 16:00:15;
`src/fpa/variance.py` created 16:08:11; `scripts/check_variance.py`
created 16:14:25. The floor values and the ruleset (PHASE3_CONFIRMATION.md,
written in the Phase 3 review cycle) were on disk 8 minutes before the
first line of Phase 4 code existed. Structurally, the floor-generating
code (`validate_rolling.py`) computes errors only from (forecast, actual)
pairs — it has no view of driver contributions, so the floor cannot have
been fit to them. (No git commits exist on the branch, so filesystem
timestamps are the record — noted as such, not overclaimed.)

**Robustness of the conclusion to the floor value (the "fit to make
ASRPC win" objection, tested directly):** signal counts under floor
multipliers 0.5×/1×/1.5×/2× (`scripts/check_sensitivity.py`):

| driver | x0.5 | x1.0 | x1.5 | x2.0 |
|---|---|---|---|---|
| price (ASRPC) | 48 | 37 | 23 | 12 |
| volume | 9 | 1 | 0 | 0 |
| mix | 2 | 0 | 0 | 0 |

Price dominates at every multiplier across a 4× range of floor
definitions. The 60%-of-sample claim at the pinned 1× is representative of
a stable pattern — the answer does not depend on the exact floor number.

## Findings — revenue line (the locked question's evidence)

Mean abs contribution per quarter, all 62 pairs vs signal-only:

| driver | all ($K/q) | signal-only ($K/q) | signal quarters |
|---|---|---|---|
| **price (ASRPC)** | **16,923** | **24,538** | **37/62** |
| volume (customers) | 3,169 | 7,650 | 1/62 |
| mix (services %) | 950 | — | 0/62 |
| residual | 2,021 | — | 0/62 |

- **ASRPC is the dominant forecast-risk driver.** It clears the noise floor
  in 37 of 62 quarters — every other revenue driver combined clears it in
  exactly one quarter. When it moves, it moves ~$24.5M/quarter.
- **The customer-count forecast is genuinely tight**: MAPE 0.98%, one signal
  quarter in 62. The net-adds EWMA is doing its job.
- **Services mix never moves the needle** (0/62) and the residual never
  does either — the identity holds, the decomposition is complete.

## Systematic mis-forecast over time (plan Phase 4: "diagnostic, not static")

| driver | MAPE | bias ($K/q) | % of avg \|actual\| |
|---|---|---|---|
| customers | 0.98% | +1,040 | +0.44% |
| ASRPC | 2.59% | −72 | −0.63% |
| revenue | 2.22% | +829 | +0.12% |
| net income | 137.0% | +3,426 | +12.55% (directional only) |

Bias split, first half vs last half of the sample:

| driver | first half | last half |
|---|---|---|
| customers | +2,730/q (+1.40%) | −650/q (−0.24%) |
| ASRPC | −297/q (−2.61%) | +154/q (+1.34%) |
| revenue | −8,689/q (−1.58%) | +10,346/q (+1.31%) |

> Correction (2026-08-18, Phase 5 build): the original half-split sorted
> pairs by *actual value* instead of by period end (a bug — the comment said
> "by actual period end"). Customers and revenue are monotonic over the
> sample, so their numbers were unaffected; ASRPC is not monotonic, so its
> split was scrambled. Re-sorted chronologically (period end, ties by
> vantage) and re-run: ASRPC first half −2.61% (was −1.89%), last half
> +1.34% (was +0.60%). Conclusion unchanged — offsetting errors were a
> first-half phenomenon, both drivers converged, revenue flipped sign.
> `variance.py` and the Phase 5 dashboard now share the same ordering and
> agree exactly.

- **The classic offsetting-error pattern (SKILL.md §5) existed — and it was
  a first-half phenomenon.** Early in the sample the model under-forecast
  customer counts (+1.40%) and over-forecast ASRPC (−2.61%); the two
  partially cancelled in revenue. In the last half both biases have
  converged to ≈ ±0.2–1.3% — the model is not statically wrong, the
  pattern shifted as the business accelerated into 2025-26.
- **Revenue bias flipped sign over time** (−1.58% → +1.31%): the model
  consistently over-forecast through the slowdown, and now consistently
  under-forecasts through the recovery. The EWMA net-adds trend is
  directionally correct but lags the regime shift — the same limitation
  documented in Phase 3, now visible in the bias record.
- **Net income MAPE 137% is inflated by loss quarters** (division by tiny
  |actual| — the SKILL.md §5 distortion, not new information). Directional
  read: the model misses net income by +12.6% of avg |actual|, driven by
  margin-recovery timing (below).

## Findings — net income line (directional only, per noise floor rule 4)

| driver | all ($K/q) | signal-only ($K/q) | signal quarters |
|---|---|---|---|
| opex_effect (margin timing) | 21,314 | 31,043 | 32/62 |
| interest_effect | 13,922 | 21,563 | 14/24 |
| tax_effect | 5,771 | 10,042 | 9/24 |
| revenue_effect | 548 | 1,081 | 5/62 |

- **Net income is an opex story, not a revenue story**: margin-recovery
  timing drives 32/62 quarters above the floor; the revenue miss
  contributes ~$0.5M/quarter — negligible. Revenue accuracy does not buy
  net-income accuracy at this margin structure (opex ≈ 87% of revenue).
- **Net interest is the second driver (14/24 signal)**: the EWMA of net
  interest over full history lags the rising-cash-yield regime (interest
  income went from near-zero to material as cash balances grew). The
  `interest_effect` is systematically negative in recent vantages.
- Tax_effect 9/24 signal on 24 profitable quarters — the THIN sample
  (PHASE2) doing what it was flagged for.

## The locked question — answer, with the noise floor applied

**Which revenue driver carries the highest forecast risk for HubSpot over
2026-Q3 → 2027-Q2: ASRPC (price).** Evidence and rule compliance:

1. **Clears the floor (rule 5)**: 37/62 historical quarters above the
   pinned floor, mean abs $24.5M/quarter when signal — vs volume $7.7M
   (1 quarter) and mix 0 quarters. The winner clears its floor on 60% of
   the sample.
2. **Beats the runner-up (rule 3)**: $24.5M vs $7.7M mean abs signal
   contribution — far beyond any 0.5×floor tie band at every horizon
   (1Q floor ≈ $11.6M at current scale).
3. **Forward exposure matches the historical evidence**: the live base
   forecast assumes flat-mean ASRPC growth (+1.07%/q); Phase 2 sensitivity
   showed ASRPC ±0.3pp/q moves revenue ±0.3–1.2% — the same magnitude as
   the historical price miss. Volume (net adds) sensitivity is ±0.2–0.9%.
4. **Not asserted**: anything about retention quality (NRR) — it is not
   separable from net volume with quarterly disclosures (Path (a) decision,
   PHASE1). Retention risk is inside the volume driver's error band, which
   is small — the honest statement is that retention is *not* the
   identifiable risk, not that it is zero.

**Secondary question — heuristic range on next quarter's revenue (NOT a
confidence interval):** 2026-Q3 base forecast $945.96M ± 1.23% → **$934.3M
– $957.6M**. Labeling, deliberately: this is the model's own mean abs
error applied symmetrically around a single point forecast — a gut-check
heuristic, not a statistical bound. It carries no distributional
assumption and makes no allowance for the asymmetric risk the Phase 4
finding itself identifies: ASRPC — the driver with the highest forecast
risk — is the most likely source of a miss beyond the band, and the
historical record shows revenue bias flipping sign through regime changes
(EWMA lag), so a regime shift can push the miss past ±1.23% in one
direction. Treat the band as "roughly where revenue lands if this
regime continues," nothing stronger.

## Phase 3 gate re-opened and closed

| Phase 3 gate | result |
|---|---|
| Net-income miss explained | **PASS (directional)** — the 1Q-ahead −21.2% miss at the 2025-12-31 vantage is now decomposed in $ terms: opex_effect (margin timing) is the dominant line, net-interest lag second, tax third; revenue accuracy contributes < 1% of the miss. Precision is not claimed — every figure carries the pinned noise floor. |

## Gates

| check | result |
|---|---|
| Decomposition reconciles to the gap (revenue, all 62 pairs) | PASS (worst residual $0.00) |
| Decomposition reconciles to the gap (net income, 24 profitable pairs) | PASS (worst residual $0.07) |
| Noise floor read from pinned forecast_error_metrics.json (not re-derived) | PASS |
| Floor units correct (JSON % → /100) | PASS (bug caught pre-interpretation) |
| Decomposition order-dependence checked (cross-term convention) | PASS — interaction term mean $87K/q; ranking price > volume > mix under all 3 conventions |
| Conclusion robust to floor value (0.5×–2× sweep) | PASS — price dominant at every multiplier |
| Every contribution reports sign, $ magnitude, % of forecast, floor, status | PASS (420 rows) |
| Locked-question answer asserted only per noise-floor rule 5 | PASS (ASRPC, see above) |
| Heuristic range on next-quarter revenue (labeled, not a CI) | PASS (see secondary question, relabeled) |

## Limitations (carried, not hidden)

- Net-income attribution is directional only; 38/62 pairs are pre-
  profitability or loss quarters and get no interest/tax split.
- MAPE near-zero distortion on net income (loss quarters) — bias is the
  reliable directional read there.
- Net-interest EWMA lags the yield regime (documented in Phase 3's failure
  mode, now quantified: 14/24 signal quarters).
- NRR/retention quality is inside the volume driver, not separable.
- Tax THIN sample: 3 effective data points on the live vantage.

## Phase 5 input

`variance_decomposition.csv` + `driver_bias.csv` feed the dashboard's
variance waterfall (forecast vs actual by period, driver contributions) and
the auto-narrative ("missed by $X — ASRPC did it, opex timing did the
rest"). Scenario comparison uses `rolling_forecasts.csv`.
