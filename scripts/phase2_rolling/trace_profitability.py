"""Trace GAAP profitability history 2019-Q1..2026-Q2 from the DB.

Answers: which quarters have positive pre-tax income (operating income +
interest income - interest expense), i.e. the quarters the tax rule samples
from. This is the fact-check for the "turned GAAP-profitable in 2025-Q3"
claim vs the 2024-Q3/Q4 quarters used by the tax filter.
"""
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data/processed/fpa.duckdb"

con = duckdb.connect(str(DB), read_only=True)
rows = con.execute("""
    SELECT period_end, operating_income, interest_income, interest_expense,
           net_income
    FROM financials_quarterly
    WHERE period_end >= '2018-12-31'
    ORDER BY period_end
""").fetchall()
con.close()

print(f"{'period_end':<12} {'pre_tax':>10} {'net_income':>10}  status")
for pe, oi, ii, ie, ni in rows:
    pre_tax = (oi or 0.0) + (ii or 0.0) - (ie or 0.0)
    status = "PROFITABLE" if pre_tax > 0 else "loss"
    flag = "  <-- in tax sample" if pre_tax > 0 else ""
    print(f"{str(pe):<12} {pre_tax:>10,.0f} {ni or 0.0:>10,.0f}  {status}{flag}")

profitable = [str(pe) for pe, oi, ii, ie, ni in rows
              if (oi or 0.0) + (ii or 0.0) - (ie or 0.0) > 0]
print(f"\nProfitable quarters in window: {len(profitable)}")
print("  " + ", ".join(profitable))
sys.exit(0)