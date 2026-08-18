import duckdb

con = duckdb.connect("data/processed/fpa.duckdb", read_only=True)
r = con.execute("""
    SELECT period_end, customer_count, net_new_customers, asrpc, nrr
    FROM kpi_quarterly WHERE period_end >= '2022-03-31' ORDER BY period_end
""").fetchall()
print(f"{'period':<12}{'customers':>10}{'net_adds':>9}{'asrpc':>9}{'asrpc_g%':>9}{'nrr':>5}")
prev = None
for x in r:
    g = 100.0 * (x[3] / prev[3] - 1) if prev else None
    nrr = f"{x[4]:.0f}" if x[4] else ""
    print(f"{str(x[0]):<12}{x[1]:>10,.0f}{x[2]:>9,.0f}{x[3]:>9,.0f}"
          f"{f'{g:.2f}' if g is not None else '':>9}{nrr:>5}")
    prev = x
con.close()