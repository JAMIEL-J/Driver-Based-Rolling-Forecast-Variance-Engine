# Phase 5 — Dashboard + Auto-Narrative: Confirmation

Status: DONE (2026-08-18)

## What Phase 5 adds

The Phase 1–4 outputs become a human-facing, self-explaining surface. Two
deliverables, both headless-safe and reproducible from persisted artifacts
(the dashboard computes nothing new — it renders what the engine already
validated):

- `src/fpa/dashboard.py` — Streamlit app, 5 tabs:
  1. **Latest quarter** — KPI cards (revenue, net income, customers, ASRPC
     with deltas vs forecast), the auto-narrative for the newest landed
     pair, revenue waterfall, directional net-income bars
  2. **Forecast vs actual** — pick any forecast vintage and metric; the
     base-scenario forecast trajectory over the vintage's 4 quarters with
     landed actuals marked against history
  3. **Variance waterfall** — any of the 62 (as_of → period_end) pairs;
     waterfall per revenue driver + directional NI contribution table with
     noise-floor status per driver
  4. **Scenarios** — the live 2026-Q3 → 2027-Q2 scenario fan (base bold,
     named scenarios, sensitivity bands) plus rolling 1Q-ahead behavior
     across all vantages vs landed actuals
  5. **Driver bias & signal** — MAPE/signed bias table, bias by sample
     half (persistent or fading?), signal counts per driver under the
     pinned noise floor
- `src/fpa/narrative.py` — headless narrative generator; CLI writes
  `data/processed/narratives.csv` (62 narratives, one per decomposable
  pair). The dashboard pulls the narrative from the same CSV the CLI
  produces — one source of truth.
- Run: `streamlit run src/fpa/dashboard.py` (project root, streamlit
  >= 1.30 per requirements.txt).

## Narrative rules — same discipline as Phase 4

Each narrative is generated from the decomposition rows + noise floor, in
plain English, and refuses to over-claim:

- **Revenue:** "revenue beat/missed forecast by $X (Y%)". Drivers
  reporting: each driver that cleared the pinned floor is named with its
  $ contribution; below-floor movement is aggregated into a single
  "indistinguishable from noise at the model's own error rate" sentence
  (floor E[M][h] × |forecast|, e.g. ±$11.4M at 1Q-ahead). No driver is
  ranked below the floor.
- **Net income:** directional only — beat/miss amount, then either the
  named driver that cleared the floor (e.g. "margin timing (opex
  ratios) −38.9M") or the explicit refusal: the net-income forecast error
  at that horizon (65.7% at 1Q-ahead) makes the gap indistinguishable
  from the model's own noise. Loss quarters say so and report only the
  two lines a tax split cannot be computed for.
- The narrative never says "caused by" a driver below the floor, never
  reports a % attribution for net income, and never invents a confidence
  interval. Sample (latest landed pair, vintage 2026-03-31 → 2026-06-30):

  > revenue missed forecast by $14.4M (-1.54%). No revenue driver cleared
  > the noise floor (±$11.4M) — the miss is indistinguishable from noise
  > at the model's own error rate (below-floor movement totaled $14.5M).
  > Net income beat forecast by $13.8M. directional only: no net-income
  > driver cleared the noise floor (net-income forecast error is 65.7% at
  > 1Q-ahead — the gap is inside the model's own noise).

## Verification

- `python -m fpa.narrative` — 62 narratives written, UTF-8 CSV confirmed
  (console mojibake on ± is cp1252 display only). Phrasing checked on the
  latest landed pair (no-signal case above) and a loss-quarter pair
  (2022-06-30: "Actual pre-tax <= 0 (loss quarter) — no tax split;
  directional only (no % attribution): margin timing (opex ratios) −38.9M").
- Dashboard smoke-tested headless (`--server.headless true`) and
  interactively via Playwright: all 5 tabs render without exceptions
  (checked for Streamlit error banners + console errors), charts render
  (waterfall for the latest pair: $926.2M forecast − $5.1M volume − $7.6M
  price − $1.7M mix + $0.0M residual = $911.7M actual — the ORIGINAL
  numbers, see the audit below), KPI deltas match the narrative, and the
  bias-by-half chart matches `variance.py` exactly.
- Bugs caught during the build, all fixed: (1) `sorted()` on a 2D numpy
  array of pairs; (2) string vs `date` key mismatch between
  `variance_decomposition.csv` (strings) and the rolling-base/actuals
  dicts (dates) — the same class of bug caught in Phase 4; (3) Streamlit
  duplicate element IDs from identical waterfall figures in two tabs —
  unique `key=` per chart; (4) scenario CSV has a `metric` column — pivot
  filtered to revenue; (5) `$...$` in narrative text rendered as LaTeX in
  `st.info` — dollar signs escaped on display.

## Correction made after the chart-source audit (2026-08-18)

Requested: "check all the charts are actually getting original numbers".
A new gate, `scripts/check_dashboard_sources.py`, traces every chart's
values to its source file (DuckDB actuals, rolling_forecasts.csv,
variance_decomposition.csv, driver_bias.csv, forecast_scenarios.csv,
forecast_base.csv, narratives.csv). It caught two real bugs:

1. **Scenario fan truncated to one scenario.** `drivers.py` opened
   `forecast_scenarios.csv` in write mode inside the per-scenario loop, so
   each scenario overwrote the previous one — only `asrpc_g+0.0030` (48
   rows) survived on disk. The Scenarios chart was plotting a single gray
   line, and the bold `base` trace never existed. Fixed with a single-pass
   `save_scenarios()` (base + 10 scenarios = 528 rows); the fan now
   renders 11 traces with base bold, named scenarios, and the 8 gray
   sensitivity bands, all matching `drivers.py` output exactly.
2. **Waterfall and KPI reconstructed, not original.** The waterfall
   recovered the Forecast bar from the rounded `pct_of_forecast` column
   (`|contribution| / |pct|`) and built the Actual bar as
   forecast + Σdrivers. Rounding to 2 decimals makes that reconstruction
   drift — up to **$122.19M** on the worst pair (2025-03-31 → 2026-03-31)
   and **$8.3M on the headline KPI** (displayed $920.0M actual vs the true
   $911.7M in the DB; displayed $934.4M forecast vs the true $926.2M).
   The delta (−$14.4M) was coincidentally right, which is why the earlier
   self-consistency check passed. Fixed: the waterfall now takes the
   ORIGINAL rolling-base forecast and the DB actual as its endpoints; the
   KPI card reads the DB actual directly. Re-verified: waterfall identity
   holds to $0.00K across all 62 pairs, and every rendered chart value
   matches its source file (17/17 checks PASS).

Both fixes change only what the dashboard *displays* — the decomposition
CSV, bias CSV, and narratives are untouched, so the locked-question
answer (ASRPC/price, 37/62) is unaffected.

## UI redesign (2026-08-18)

Requested: "redesign the UI with an advanced, user-friendly interface;
make charts single row, not 2 in a row; remove SKILL.md and phase
references from the UI text."

- **Layout:** every chart is now full-width and stacked vertically (the
  waterfall/NI side-by-side columns and the bias-table/chart columns are
  gone). The only remaining horizontal rows are the 4 KPI cards and the
  two selectors on the Forecast-vs-actual tab.
- **Readability:** each chart gained a "How to read" caption; KPI cards
  gained `help` tooltips explaining what each number means; the header
  now shows data freshness (vantages / pairs / data-through date).
- **Units:** revenue gap and net-income gap charts are $M end-to-end
  (title, axis, labels) — previously the titles said ($K) while labels
  were $M.
- **Text cleanup:** "SKILL.md §5" removed from the bias section header;
  "SKILL.md §2" removed from the method expander; zero SKILL.md or phase
  references remain in any user-facing text (verified in the rendered
  page).
- **LaTeX fix:** `$...$` in `st.markdown`/`st.caption` is interpreted as
  math, which silently ate `$87K/q`, `$0.00`, `$934.3M` etc. in the
  method expander (rendered as "87K/q—rankingidentical..."). All dollar
  signs in markdown text are now escaped (`\$`); verified rendering
  shows the values intact.
- **Metric delta color fix:** Streamlit colors `st.metric` deltas by the
  leading character of the delta string — `$-14.4M` (dollar before the
  minus) was parsed as sign-less and rendered GREEN, so the revenue and
  ASRPC cards showed green for unfavorable misses. All deltas are now
  formatted sign-first (`-$14.4M`, `-$100`); verified: revenue red,
  ASRPC red, customers red, net income green (actual beat forecast).
- Re-verified in the browser: 8 charts render with values matching the
  source files, 0 console errors.

## Correction made to Phase 4 (half-split sort bug)

The Phase 5 bias-by-half chart recomputes the split from the same inputs
and did not match the Phase 4 published numbers, so the Phase 4 code was
re-examined: `variance.py` was sorting the sample halves by *actual
value* (`pairs.sort(key=lambda p: p[1])` — the comment said "by actual
period end"). Customers and revenue are monotonic over the sample, so
their numbers were unaffected; ASRPC is not monotonic (decline then
recovery), so its split was scrambled. Fixed to sort chronologically
(period end, ties by vantage) — the same ordering the dashboard uses —
and re-run:

| driver | first half (was) | last half (was) | first half (now) | last half (now) |
|---|---|---|---|---|
| customers | +1.40% | −0.24% | +1.40% | −0.24% |
| ASRPC | −1.89% | +0.60% | **−2.61%** | **+1.34%** |
| revenue | −1.58% | +1.31% | −1.58% | +1.31% |

Conclusion unchanged — offsetting errors were a first-half phenomenon,
both drivers converged, revenue bias flipped sign through the EWMA lag —
only the ASRPC magnitudes corrected. Noted in PHASE4_CONFIRMATION.md.
The locked-question answer (ASRPC/price is the highest-risk driver, 37/62
signal quarters) does not depend on the half-split and is untouched.

## How to reproduce

```
python -m fpa.narrative            # regenerate narratives.csv (src/)
python scripts/check_dashboard_sources.py  # chart-source gate (project root)
streamlit run src/fpa/dashboard.py # open http://localhost:8501
```

## Gates

- [x] Dashboard renders all five sections headless (verified via
      Playwright, no error banners, no console errors)
- [x] Every number on the dashboard traces to a persisted engine artifact
      (DuckDB actuals, rolling_forecasts.csv, variance_decomposition.csv,
      driver_bias.csv, forecast_scenarios.csv, forecast_base.csv,
      narratives.csv) — enforced by `scripts/check_dashboard_sources.py`
      (17 checks, all PASS); waterfall endpoints are the original
      forecast/actual, never reconstructed from rounded percentages
- [x] Scenario fan complete on disk (11 scenarios × 12 metrics × 4
      periods = 528 rows) and rendered (base bold, named scenarios, 8
      sensitivity bands)
- [x] Narrative refuses to over-claim: no ranking below the pinned floor,
      no % attribution on net income, loss quarters flagged, no
      confidence-interval language
- [x] Narrative CSV is the single source for dashboard narrative text
      (CLI and dashboard share `narrative_for`)
- [x] Phase 4 half-split bug corrected and both tools agree exactly
