"""Compare flat-mean vs EWMA opex: what exactly moved in the base projection."""
import os
import sys

sys.path.insert(0, os.path.join(os.getcwd(), "src"))
import duckdb

from fpa.drivers import load_actuals, estimate_trends, project

con = duckdb.connect("data/processed/fpa.duckdb", read_only=True)
a = load_actuals(con)
results = {}
for method in ["mean", "ewma"]:
    t = estimate_trends(a, ratio_method=method)
    p = project(a, t)
    results[method] = {"t": t, "p": p}
con.close()

print(f"{'metric':<14} {'flat mean':>14} {'ewma':>14} {'delta':>10}")
for row_name, key in [("customers Q1", ("customers", 0)),
                      ("customers Q4", ("customers", 3)),
                      ("asrpc Q1", ("asrpc", 0)),
                      ("asrpc Q4", ("asrpc", 3)),
                      ("sub_rev Q1", ("sub_rev", 0)),
                      ("sub_rev Q4", ("sub_rev", 3)),
                      ("services Q1", ("services_rev", 0)),
                      ("services Q4", ("services_rev", 3)),
                      ("revenue Q1", ("revenue", 0)),
                      ("revenue Q4", ("revenue", 3))]:
    m, i = key
    a_ = results["mean"]["p"].rows[m][i]
    b_ = results["ewma"]["p"].rows[m][i]
    print(f"{row_name:<14} {a_:>14,.0f} {b_:>14,.0f} {b_-a_:>+10,.0f}")

print()
print("trend deltas: svc% {:.4f} -> {:.4f} ({:+.4f})".format(
    results["mean"]["t"].services_pct_of_total,
    results["ewma"]["t"].services_pct_of_total,
    results["ewma"]["t"].services_pct_of_total - results["mean"]["t"].services_pct_of_total))
for name, attr in [("cor", "cor_pct"), ("sm", "sm_pct"), ("rd", "rd_pct"),
                   ("ga", "ga_pct")]:
    a_ = getattr(results["mean"]["t"], attr)
    b_ = getattr(results["ewma"]["t"], attr)
    print("  opex {:<4} {:.2f}% -> {:.2f}% ({:+.2f}pp)".format(
        name, a_ * 100, b_ * 100, (b_ - a_) * 100))
print("net_interest: {:.0f} -> {:.0f}".format(
    results["mean"]["t"].net_interest, results["ewma"]["t"].net_interest))