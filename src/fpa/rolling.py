"""Phase 3: rolling forecast engine.

Re-forecasts the next 4 quarters from each historical as-of vantage point,
for every scenario. This is what makes Phase 4 possible: each forecast's
first quarter gets compared against the actual that followed, and the gap is
decomposed by driver (customer count miss vs ASRPC miss vs opex overrun).

Design:
    run_forecast(as_of)          — one vantage: trends on data <= as_of,
                                   project 4 quarters ahead
    rolling_forecasts(as_ofs)    — full history of re-forecasts

Output: data/processed/rolling_forecasts.csv
    (as_of, scenario, period_end, metric, value)
"""
from __future__ import annotations

import csv
import sys
from datetime import date
from pathlib import Path

import duckdb

from fpa.drivers import (Actuals, Projection, estimate_trends, load_actuals,
                         project, scenarios)

ROOT = Path(__file__).resolve().parents[2]
DB = str(ROOT / "data/processed/fpa.duckdb")
OUT = ROOT / "data/processed/rolling_forecasts.csv"


def run_forecast(con: duckdb.DuckDBPyConnection, as_of: date,
                 with_scenarios: bool = True) -> dict:
    """Forecast 4 quarters after `as_of` (inclusive cutoff for data)."""
    a = load_actuals(con, as_of=as_of)
    t = estimate_trends(a)
    base = project(a, t)
    out = {"base": base, "trends": t}
    if with_scenarios:
        out["scenarios"] = scenarios(a, t, base)
    return out


def next_period(pe: date) -> date:
    y, m = pe.year, pe.month + 3
    if m > 12:
        y, m = y + 1, 3
    return date(y, m, 30)


def rolling_forecasts(con, as_ofs) -> list[dict]:
    """Returns rows for the CSV: dict per (as_of, scenario, metric, period)."""
    rows = []
    for as_of in as_ofs:
        a = load_actuals(con, as_of=as_of)
        if len(a.period_end) < 4:  # need enough history for trends
            continue
        t = estimate_trends(a)
        base = project(a, t)
        projs = {"base": base, **scenarios(a, t, base)}
        for scen, p in projs.items():
            for i, pe in enumerate(p.periods):
                for m in p.metrics:
                    rows.append({
                        "as_of": as_of.isoformat(),
                        "scenario": scen,
                        "period_end": pe.isoformat(),
                        "metric": m,
                        "value": round(p.rows[m][i], 1),
                    })
    return rows


def main():
    as_ofs = []
    for y in range(2022, 2027):
        for m, d in ((3, 31), (6, 30), (9, 30), (12, 31)):
            pe = date(y, m, d)
            if pe <= date(2026, 6, 30):
                as_ofs.append(pe)

    con = duckdb.connect(DB, read_only=True)
    rows = rolling_forecasts(con, as_ofs)
    con.close()

    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["as_of", "scenario", "period_end",
                                          "metric", "value"])
        w.writeheader()
        w.writerows(rows)
    print(f"Saved {len(rows)} rows -> {OUT}")

    # spot check: as-of 2025-12-31 base forecast vs actual 2026-06-30
    actuals = _actuals_for_spotcheck()
    for as_of, target in [("2025-12-31", "2026-06-30")]:
        print(f"\nSpot check: forecast made {as_of} for {target} (base):")
        for m in ["customers", "asrpc", "revenue", "net_income"]:
            fr = [r for r in rows if r["as_of"] == as_of and r["scenario"] == "base"
                  and r["period_end"] == target and r["metric"] == m][0]["value"]
            ac = actuals[target][m]
            print(f"  {m:<12} fcast {fr:>12,.0f}  actual {ac:>12,.0f}  "
                  f"({100*(fr-ac)/ac:+.1f}%)")


def _actuals_for_spotcheck():
    con = duckdb.connect(DB, read_only=True)
    rows = con.execute("""
        SELECT k.period_end, k.customer_count, k.asrpc, f.revenue, f.net_income
        FROM kpi_quarterly k JOIN financials_quarterly f USING (period_end)
        WHERE k.period_end IN ('2026-03-31','2026-06-30') ORDER BY k.period_end
    """).fetchall()
    con.close()
    return {str(r[0]): {"customers": r[1], "asrpc": r[2], "revenue": r[3],
                        "net_income": r[4]} for r in rows}


if __name__ == "__main__":
    sys.exit(main())