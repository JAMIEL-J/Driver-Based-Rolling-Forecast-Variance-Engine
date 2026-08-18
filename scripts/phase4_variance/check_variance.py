"""Verify Phase 4 decomposition reconciles for every pair.

For each (as_of, period_end) with a landed actual:
  revenue  : volume + price + mix + residual == actual - forecast revenue (exact)
  net_income: revenue_effect + opex_effect + interest_effect + tax_effect
              == actual - forecast net income (exact when actual pre-tax > 0)
Prints the worst reconciliation residuals and one worked example.
"""
import csv
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import duckdb
from fpa.drivers import estimate_trends, load_actuals
from fpa.variance import (OUT_DECOMP, decompose, load_rolling_base,
                          prev_period)

ROOT = Path(__file__).resolve().parents[2]
con = duckdb.connect(str(ROOT / "data/processed/fpa.duckdb"), read_only=True)
full = load_actuals(con)
fcast = load_rolling_base()

by_asof = {}
for (as_of, pe) in fcast:
    by_asof.setdefault(as_of, []).append(pe)
for k in by_asof:
    by_asof[k].sort()

worst_rev, worst_ni = 0.0, 0.0
n_rev, n_ni = 0, 0
example = None
for as_of in sorted(by_asof):
    a = load_actuals(con, as_of=as_of)
    t = estimate_trends(a)
    for h, pe in enumerate(by_asof[as_of], start=1):
        f = fcast[(as_of, pe)]
        if full.revenue.get(pe) is None:
            continue
        prev = prev_period(pe)
        actual = {
            "cust_prev": full.customers.get(prev),
            "customers": full.customers[pe],
            "asrpc": full.asrpc[pe],
            "sub_rev": full.sub_rev[pe],
            "services_rev": full.services_rev[pe],
            "revenue": full.revenue[pe],
            "cost_of_revenue": full.cost_of_revenue[pe],
            "sales_marketing": full.sales_marketing[pe],
            "research_development": full.research_development[pe],
            "general_admin": full.general_admin[pe],
            "operating_income": full.operating_income[pe],
            "net_income": full.net_income[pe],
            "interest_income": full.interest_income[pe] or 0.0,
            "interest_expense": full.interest_expense[pe] or 0.0,
        }
        rev_drivers, ni_drivers, ni_note, rev_gap, ni_gap = \
            decompose(f, actual, t, h, {})
        rev_sum = sum(c for _, c in rev_drivers)
        r = rev_sum - rev_gap
        worst_rev = max(worst_rev, abs(r))
        n_rev += 1
        a_pre = actual["operating_income"] + actual["interest_income"] \
            - actual["interest_expense"]
        if a_pre > 0:
            # exact reconciliation is only claimed when the full split runs
            # (loss quarters keep only revenue_effect + opex_effect)
            ni_sum = sum(c for _, c in ni_drivers)
            r_ni = ni_sum - ni_gap
            worst_ni = max(worst_ni, abs(r_ni))
        n_ni += 1
        if example is None and pe == date(2026, 3, 31) and as_of == date(2025, 12, 31):
            example = (as_of, pe, h, f, actual, t, rev_drivers, ni_drivers,
                       rev_gap, ni_gap, ni_note)
con.close()

print(f"pairs checked: revenue {n_rev}, net_income {n_ni}")
print(f"worst revenue reconciliation residual: {worst_rev:+.2f} $K")
print(f"worst net_income reconciliation residual: {worst_ni:+.2f} $K")

if example:
    as_of, pe, h, f, actual, t, rev_drivers, ni_drivers, rev_gap, ni_gap, ni_note = example
    print(f"\nworked example: as_of {as_of}, period_end {pe}, h={h}")
    print(f"  forecast revenue {f['revenue']:,.0f}  actual {actual['revenue']:,.0f}"
          f"  gap {rev_gap:+,.1f}")
    for name, c in rev_drivers:
        print(f"    {name:<10} {c:+,.1f}")
    print(f"    sum {sum(c for _, c in rev_drivers):+.1f}")
    print(f"  forecast net_income {f['net_income']:,.0f}  actual {actual['net_income']:,.0f}"
          f"  gap {ni_gap:+,.1f}  [{ni_note}]")
    for name, c in ni_drivers:
        print(f"    {name:<16} {c:+,.1f}")
    print(f"    sum {sum(c for _, c in ni_drivers):+.1f}")
    print(f"  forecast asrpc {f['asrpc']:,.1f}  actual {actual['asrpc']:,.1f}")
    print(f"  forecast customers {f['customers']:,.0f}  actual {actual['customers']:,.0f}"
          f"  (prev {actual['cust_prev']:,.0f})")
    print(f"  t: net_interest {t.net_interest:+,.1f}  eff_tax {t.eff_tax_rate*100:.2f}%")