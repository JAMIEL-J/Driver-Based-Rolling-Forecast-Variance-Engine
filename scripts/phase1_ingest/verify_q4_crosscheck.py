"""Cross-check derived Q4 2021 revenue against the Q4 2021 earnings release."""
import duckdb

con = duckdb.connect(r"J:\Finance Projects\Driver-Based Rolling Forecast and Variance Engine\data\processed\fpa.duckdb", read_only=True)

rows = con.execute(
    "SELECT f.period_end, f.revenue, f.net_income, m.source, m.derivation_method "
    "FROM financials_quarterly f JOIN financials_meta m "
    "ON f.period_end = m.period_end AND m.tag = 'RevenueFromContractWithCustomerExcludingAssessedTax' "
    "WHERE f.period_end IN ('2021-09-30', '2021-12-31')"
).fetchall()
for r in rows:
    print(r)

# Q4 2021 revenue check: PR says 369,309K; annual 1,300,658K; Q1-Q3 sum should equal the diff
q1 = con.execute("SELECT revenue FROM financials_quarterly WHERE period_end = '2021-03-31'").fetchone()[0]
q2 = con.execute("SELECT revenue FROM financials_quarterly WHERE period_end = '2021-06-30'").fetchone()[0]
q3 = con.execute("SELECT revenue FROM financials_quarterly WHERE period_end = '2021-09-30'").fetchone()[0]
q4 = con.execute("SELECT revenue FROM financials_quarterly WHERE period_end = '2021-12-31'").fetchone()[0]
print(f"\n2021 quarters: Q1={q1} Q2={q2} Q3={q3} Q4={q4}")
print(f"sum Q1-Q4 = {q1+q2+q3+q4} (annual PR = 1,300,658)")
print(f"Q4 PR figure = 369,309; DB = {q4}; diff = {q4 - 369_309}")
con.close()