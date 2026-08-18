"""Second derived-Q4 cross-check: 2025-Q4 revenue vs press release.

The DB stores QUARTERLY values (YTD differencing applied at ingest), so the
check is direct: DB Q4-2025 revenue vs the Q4 2025 press release figure, plus
the Q1-Q4 sum vs the FY2025 PR figure.

Ground truth (Q4 2025 PR, SEC exhibit hubs-ex99_1.htm, filed 2026-02-11):
  - Q4 2025 total revenue: $846.7 million
  - FY2025 total revenue: $3.13 billion (PR rounds to 0.01B)
  - Customers at 2025-12-31: 288,706
  - ASRPC Q4 2025: $11,683
"""
import duckdb
import sys

DB = "data/processed/fpa.duckdb"

PR_Q4_2025_REVENUE_K = 846_700.0
PR_FY2025_REVENUE_K = 3_130_000.0   # "$3.13 billion" -> 3,130,000K; rounding band +-5,000K
TOLERANCE_Q4_K = 200.0              # PR rounds to 0.1M -> +/-50K; generous 200K
TOLERANCE_FY_K = 5_000.0            # PR rounds to 0.01B

con = duckdb.connect(DB, read_only=True)

q4 = con.execute("""
    SELECT revenue FROM financials_quarterly WHERE period_end = '2025-12-31'
""").fetchone()[0]
q3 = con.execute("""
    SELECT revenue FROM financials_quarterly WHERE period_end = '2025-09-30'
""").fetchone()[0]

rows_q = con.execute("""
    SELECT period_end, revenue FROM financials_quarterly
    WHERE period_end IN ('2025-03-31','2025-06-30','2025-09-30','2025-12-31')
    ORDER BY period_end
""").fetchall()
annual = sum(r[1] for r in rows_q)

print("Q4 2025 revenue (DB):      {:>12,.1f}K".format(q4))
print("Q4 2025 revenue (PR):      {:>12,.1f}K".format(PR_Q4_2025_REVENUE_K))
print("Q4 diff:                   {:>12,.1f}K  (tol {:.0f}K)".format(abs(q4 - PR_Q4_2025_REVENUE_K), TOLERANCE_Q4_K))
print()
for r in rows_q:
    print(f"  {r[0]}  {r[1]:>12,.1f}K")
print("Q1-Q4 2025 sum (DB):       {:>12,.1f}K".format(annual))
print("FY2025 revenue (PR):       {:>12,.1f}K  (\"$3.13 billion\")".format(PR_FY2025_REVENUE_K))
print("FY diff:                   {:>12,.1f}K  (tol {:.0f}K)".format(abs(annual - PR_FY2025_REVENUE_K), TOLERANCE_FY_K))

# Stream B KPI cross-check from same PR
kpi = con.execute("""
    SELECT customer_count, asrpc FROM kpi_quarterly WHERE period_end = '2025-12-31'
""").fetchone()
print()
print("Customers 2025-12-31 (DB): {:>12,}   PR: 288,706".format(kpi[0]))
print("ASRPC Q4 2025 (DB):        {:>12,.0f}   PR: $11,683".format(kpi[1]))

ok = (abs(q4 - PR_Q4_2025_REVENUE_K) <= TOLERANCE_Q4_K
      and abs(annual - PR_FY2025_REVENUE_K) <= TOLERANCE_FY_K
      and kpi[0] == 288_706 and abs(kpi[1] - 11_683) < 1.0)
print(f"\n{'PASS' if ok else 'FAIL'} — second derived-Q4 cross-check (2025-Q4)")
con.close()
sys.exit(0 if ok else 1)