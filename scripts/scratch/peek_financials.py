import duckdb

con = duckdb.connect("data/processed/fpa.duckdb", read_only=True)
print("financials_quarterly:",
      [c[0] for c in con.execute("DESCRIBE financials_quarterly").fetchall()])
r = con.execute("""
    SELECT period_end, revenue, cost_of_revenue,
           sales_marketing, research_development, general_admin
    FROM financials_quarterly
    WHERE period_end >= '2025-06-30' ORDER BY period_end
""").fetchall()
for x in r:
    print(x)
con.close()