"""Full implied quarterly effective tax rate series, to check whether the
trailing-window median (18.5%) is stable or window-dependent.

Implied rate = (pre-tax income - net income) / pre-tax income,
pre-tax = operating income + interest income - interest expense.
Discrete items (one-time legal reserves, tax benefits) show up as spikes.
"""
import duckdb

con = duckdb.connect("data/processed/fpa.duckdb", read_only=True)
r = con.execute("""
    SELECT period_end, operating_income, interest_expense, interest_income,
           net_income
    FROM financials_quarterly
    WHERE period_end >= '2019-03-31' ORDER BY period_end
""").fetchall()
con.close()

print(f"{'period':<12}{'op_inc':>11}{'int_net':>10}{'pre_tax':>11}{'net_inc':>11}{'rate%':>8}")
rates = []
for pe, oi, ie, ii, ni in r:
    ie_v = ie or 0.0
    ii_v = ii or 0.0
    pre = oi + ii_v - ie_v
    rate = (pre - ni) / pre if pre > 0 else None
    if rate is not None:
        rates.append((pe, rate))
    print(f"{str(pe):<12}{oi:>11,.0f}{ii_v - ie_v:>10,.0f}{pre:>11,.0f}"
          f"{ni:>11,.0f}{f'{rate*100:.1f}' if rate is not None else 'n/a':>8}")

import statistics
vals = [r for _, r in rates]
print(f"\nFull window: n={len(vals)} median={statistics.median(vals)*100:.1f}% "
      f"mean={statistics.fmean(vals)*100:.1f}%")
# rolling 4-quarter medians to test stability
print("Rolling 4Q medians:")
for i in range(len(rates) - 3):
    w = [x for _, x in rates[i:i+4]]
    print(f"  {rates[i][0]}..{rates[i+3][0]}: {statistics.median(w)*100:.1f}%")