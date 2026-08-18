---
name: fpa-analysis-techniques
description: Senior FP&A-grade calculation methods for driver-based revenue modeling, variance decomposition, rolling forecasts, and forecast accuracy scoring. Use this skill whenever building or reviewing a financial forecasting/variance project — computing driver-based revenue builds, decomposing budget-vs-actual variance by driver (price/volume/mix), calculating churn/retention metrics from incomplete disclosures, scoring forecast accuracy, or structuring a rolling forecast. Trigger on "variance analysis," "driver-based forecast," "budget vs actual," "forecast accuracy," "rolling forecast," or "waterfall bridge." Company-specific and project-specific context does NOT belong here — see the project's own context file (e.g. GEMINI.md) for that.
---

# FP&A Analysis Techniques

Calculation methods, not project facts. This skill is deliberately company-agnostic and project-agnostic — it's the "how a senior FP&A analyst does the math" reference, reusable across any driver-based forecasting project.

## 1. Driver-based revenue build
Never model revenue as a flat growth percentage. Build it from its actual components:
- Subscription/recurring revenue = ending customer count × average revenue per customer (ARPU/ASRPC)
- Decompose customer count change: `ending customers = beginning customers + new adds − churned customers`
- Project each driver independently (new adds trend, ARPU trend, churn trend) — don't project revenue directly and back into drivers, that hides which driver is actually moving the number

## 2. Variance decomposition (price/volume/mix)
When actual differs from forecast, don't report a single delta — decompose it:
- **Volume variance** = (Actual Volume − Forecast Volume) × Forecast Price
- **Price/Rate variance** = (Actual Price − Forecast Price) × Actual Volume
- **Total variance** = Volume variance + Price variance (should reconcile to the full actual-vs-forecast gap; if it doesn't, there's a mix effect — isolate it as a third term)
- For a churn-driven business, extend this to three drivers: new-customer volume, retained-customer ARPU expansion/contraction, and churned-revenue loss. Each gets its own variance line, not a blended number.
- **When gross churn isn't disclosed (only net customer change is observable):** don't force a synthetic gross-churn line. Use net customer volume as one driver, and — if NRR/dollar retention is disclosed — treat retention quality as a separate driver in its own right, not a churn substitute. Retention quality and net volume can move independently (e.g. retention improving while net adds slow), so collapsing them loses signal.
- Always state variance in both absolute ($ or units) and relative (%) terms — a senior FP&A read wants both.

## 3. Churn and retention math (when disclosure is incomplete)
Real companies rarely report a single clean "churn rate." Standard formulas to reconstruct it:
- Gross churn ≈ 100% − Customer/Dollar Retention Rate
- Net Revenue Retention (NRR) = (Beginning Recurring Revenue + Expansion − Contraction − Churn) / Beginning Recurring Revenue
- If only NRR is available (a net figure), gross churn cannot be isolated precisely — state it as a bounded estimate, not a point figure, and show your bounding logic (e.g., "churn is at least X% given NRR of Y% and known expansion range")
- Never convert a disclosed range (e.g. "high 80s") into a fake precise decimal. Carry the range through the calculation, or use the range midpoint but flag it explicitly as an assumption, not a fact.

## 4. Rolling forecast mechanics
- A rolling forecast re-forecasts a fixed window (e.g., next 4 quarters) every time a new actual period lands — it does not stay anchored to a fixed fiscal year-end.
- Each roll should reuse driver trends from the most recent actuals, not the original forecast baseline — otherwise it's just a static forecast reissued on a schedule, not a true rolling forecast.
- Maintain a version history of each forecast vintage (what was forecast for Q3, as of Q1 vs as of Q2) — this is what makes variance-by-vintage analysis possible later.

## 5. Forecast accuracy scoring
Use these to score how good the forecast actually is, per driver:
- **MAPE (Mean Absolute Percentage Error)** = average of |Actual − Forecast| / Actual, across periods — standard accuracy metric, but distorts near zero values
- **Forecast bias** = average of (Actual − Forecast), signed, not absolute — tells you if the forecast is systematically too high or too low, which MAPE alone won't show
- Track both accuracy and bias per driver separately (customer adds, ARPU, churn) — a model can have low aggregate error while being consistently wrong in offsetting ways on two drivers. That's the finding worth surfacing.

## 6. Scenario/sensitivity structuring
- Best/base/worst case should each vary the same named drivers by explicit, stated assumptions (e.g., "worst case: churn +2pts, ARPU growth flat") — never present scenarios as unexplained output ranges with no driver logic behind them.
- Sensitivity output should show which driver the forecast is most exposed to (highest revenue impact per unit change) — this is usually the actual answer a CFO wants, more than the scenario numbers themselves.

## 7. Presentation discipline
- Lead with the "why," not the chart. A variance waterfall or scenario table supports a one-sentence explanation of what happened — it doesn't replace it.
- Disclose every assumption and every data limitation in the methodology write-up. An estimate presented as fact is the single fastest way to lose credibility with a finance audience.