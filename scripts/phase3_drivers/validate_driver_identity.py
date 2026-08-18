"""Validate the driver identity: ASRPC x average customers ~= subscription revenue.

HubSpot defines ASRPC as "total average subscription revenue per customer":
subscription revenue divided by average customers during the period. We test
which averaging convention (quarter-end vs. simple avg of start/end) closes
the identity against the PR-disclosed subscription revenue.

Output: prints per-quarter comparison and tolerance stats.
"""
import duckdb

DB = "data/processed/fpa.duckdb"

con = duckdb.connect(DB, read_only=True)
rows = con.execute("""
    SELECT k.period_end, k.asrpc, k.customer_count, k.subscription_revenue,
           LAG(k.customer_count) OVER (ORDER BY k.period_end) AS prev_customers
    FROM kpi_quarterly k
    WHERE k.period_end >= '2018-12-31' AND k.period_end <= '2026-06-30'
    ORDER BY k.period_end
""").fetchall()

print(f"{'period':<12}{'asrpc':>9}{'customers':>10}{'avg_cust':>10}"
      f"{'sub_rev':>10}{'implied_end':>11}{'implied_avg':>11}{'err_end%':>9}{'err_avg%':>9}")
worst_end, worst_avg = 0.0, 0.0
n = 0
for period, asrpc, cust, sub, prev in rows:
    if sub is None or asrpc is None or cust is None:
        continue
    if prev is None:
        continue
    avg_cust = (prev + cust) / 2.0
    implied_end = asrpc * cust / 1000.0        # $K
    implied_avg = asrpc * avg_cust / 1000.0    # $K
    err_end = 100.0 * (implied_end - sub) / sub
    err_avg = 100.0 * (implied_avg - sub) / sub
    worst_end = max(worst_end, abs(err_end))
    worst_avg = max(worst_avg, abs(err_avg))
    n += 1
    print(f"{str(period):<12}{asrpc:>9,.0f}{cust:>10,.0f}{avg_cust:>10,.0f}"
          f"{sub:>10,.0f}{implied_end:>11,.0f}{implied_avg:>11,.0f}"
          f"{err_end:>9.2f}{err_avg:>9.2f}")
print(f"\n{n} quarters | worst error (end-cust): {worst_end:.2f}% | "
      f"worst error (avg-cust): {worst_avg:.2f}%")
con.close()
