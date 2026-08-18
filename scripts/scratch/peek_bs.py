import duckdb

con = duckdb.connect("data/processed/fpa.duckdb", read_only=True)
r = con.execute("""
    SELECT period_end, cash_equivalents, short_term_investments, long_term_debt,
           convertible_notes_current, op_cash_flow, inv_cash_flow, fin_cash_flow,
           depreciation_amortization, share_based_comp, accounts_receivable,
           accounts_payable, deferred_revenue
    FROM financials_quarterly
    WHERE period_end >= '2024-03-31' ORDER BY period_end
""").fetchall()
print(f"{'period':<12}{'cash':>11}{'sti':>9}{'debt':>10}{'conv':>9}{'opcf':>11}{'invcf':>11}{'fincf':>11}{'d&a':>8}{'sbc':>8}")
for pe, c, s, d, cv, o, i, f, da, sbc, ar, ap, dr in r:
    print(f"{str(pe):<12}{c:>11,.0f}{s:>9,.0f}{d if d else 0:>10,.0f}{cv if cv else 0:>9,.0f}"
          f"{o:>11,.0f}{i:>11,.0f}{f:>11,.0f}{da:>8,.0f}{sbc:>8,.0f}")
con.close()