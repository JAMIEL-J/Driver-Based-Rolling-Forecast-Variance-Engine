import duckdb

con = duckdb.connect("data/processed/fpa.duckdb", read_only=True)
r = con.execute("""
    SELECT period_end, revenue, operating_income, interest_expense,
           interest_income, net_income
    FROM financials_quarterly
    WHERE period_end >= '2025-06-30' ORDER BY period_end
""").fetchall()
print(f"{'period':<12}{'revenue':>12}{'op_inc':>11}{'int_exp':>10}{'int_inc':>10}{'net_inc':>11}{'impl_tax':>10}{'tax_rate':>9}")
for pe, rev, oi, ie, ii, ni in r:
    ie_v = ie if ie is not None else 0.0
    ii_v = ii if ii is not None else 0.0
    tax = oi + ii_v - ie_v - ni
    print(f"{str(pe):<12}{rev:>12,.0f}{oi:>11,.0f}{ie_v:>10,.0f}{ii_v:>10,.0f}"
          f"{ni:>11,.0f}{tax:>10,.0f}{100*tax/oi:>9.1f}")
con.close()