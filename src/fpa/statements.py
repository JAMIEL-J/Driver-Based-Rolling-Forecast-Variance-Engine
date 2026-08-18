"""Phase 2 3-statement model with circularity solver.

Links the driver projection (src/fpa/drivers.py) into P&L + cash flow +
balance sheet. Circularity: interest expense/income depends on debt and cash
balances, which depend on cash flow, which depends on interest. Solved with a
plain iterative loop to a $1K tolerance (plan: "plain Python loop, converge
to tolerance").

Balance-sheet conventions (validated against actuals):
    op_cf  = NI + D&A + SBC - dAR + dAP + dDeferred
    inv_cf = capex trend (negative) + STI net change (modeled flat in base)
    fin_cf = debt issuance/repayment + buybacks trend
    cash   = prev_cash + op_cf + inv_cf + fin_cf
    if cash < MIN_CASH: borrow (debt += shortfall) -> interest expense rises
    interest_income = rate x avg cash; interest_expense = rate x avg debt

Outputs: data/processed/statements_base.csv (long format, one row per
metric/period).
"""
from __future__ import annotations

import csv
import statistics
from dataclasses import dataclass
from pathlib import Path

import duckdb

from fpa.drivers import Actuals, Projection, load_actuals, project, estimate_trends

ROOT = Path(__file__).resolve().parents[2]
DB = str(ROOT / "data/processed/fpa.duckdb")
OUT_DIR = ROOT / "data/processed"

MIN_CASH = 300_000.0        # $K minimum cash buffer before borrowing
INT_RATE = 0.025 / 4        # 2.5% annual on debt, quarterly
CASH_RATE = 0.024 / 4       # 2.4% annual on cash, quarterly
TOL = 1.0                   # $K convergence tolerance
MAX_ITER = 200

# Predefined validation threshold for the ratio-based WC model (set BEFORE
# running the check; quarterly WC swings make ±10% the acceptance bar):
#   |implied - actual| / actual <= CF_PASS_PCT  -> PASS
#   <= CF_WARN_PCT                               -> WARN (documented, usable)
#   > CF_WARN_PCT                                -> FAIL (model not usable)
CF_PASS_PCT = 10.0
CF_WARN_PCT = 15.0


@dataclass
class BSTrends:
    da: float          # depreciation & amortization, $K/q
    sbc: float         # share-based comp, $K/q
    inv_cf: float      # investing cash flow, $K/q (negative = net outflow)
    fin_cf: float      # financing cash flow, $K/q
    ar_ratio: float    # AR / revenue
    ap_ratio: float    # AP / COGS
    defrev_ratio: float  # deferred revenue / revenue


def estimate_bs_trends(con, window: int = 4) -> BSTrends:
    rows = con.execute("""
        SELECT period_end, revenue, cost_of_revenue, op_cash_flow, inv_cash_flow,
               fin_cash_flow, depreciation_amortization, share_based_comp,
               accounts_receivable, accounts_payable, deferred_revenue
        FROM financials_quarterly ORDER BY period_end
    """).fetchall()
    qs = [r[0] for r in rows][-window:]
    def mean_of(idx):
        vals = [r[idx] for r in rows if r[0] in qs and r[idx] is not None]
        return statistics.fmean(vals) if vals else 0.0
    rev = mean_of(1)
    cogs = mean_of(2)
    return BSTrends(
        da=mean_of(6),
        sbc=mean_of(7),
        inv_cf=mean_of(4),
        fin_cf=mean_of(5),
        ar_ratio=mean_of(8) / rev if rev else 0.0,
        ap_ratio=mean_of(9) / cogs if cogs else 0.0,
        defrev_ratio=mean_of(10) / rev if rev else 0.0,
    )


def build_statements(a: Actuals, p: Projection, bt: BSTrends,
                     eff_tax_rate: float = 0.185) -> dict:
    """Returns {period: {metric: value}} for the projection horizon."""
    last_pe = a.period_end[-1]
    cash = a.cash[last_pe] if hasattr(a, "cash") else None
    # pull actual cash from DB via load in main; here accept from caller
    debt = 0.0
    ar = bt.ar_ratio * a.revenue[last_pe]
    ap = bt.ap_ratio * a.cost_of_revenue[last_pe]
    defrev = bt.defrev_ratio * a.revenue[last_pe]

    out = {}
    for i, pe in enumerate(p.periods):
        rev = p.rows["revenue"][i]
        cor = p.rows["cost_of_revenue"][i]
        sm = p.rows["sales_marketing"][i]
        rd = p.rows["research_development"][i]
        ga = p.rows["general_admin"][i]
        op = p.rows["operating_income"][i]

        # circularity loop: interest <-> cash <-> debt
        int_exp = int_inc = 0.0
        for _ in range(MAX_ITER):
            pre_tax = op + int_inc - int_exp
            ni = pre_tax * (1 - eff_tax_rate)
            new_ar = bt.ar_ratio * rev
            new_ap = bt.ap_ratio * cor
            new_defrev = bt.defrev_ratio * rev
            op_cf = ni + bt.da + bt.sbc - (new_ar - ar) + (new_ap - ap) + (new_defrev - defrev)
            inv_cf = bt.inv_cf
            fin_cf = bt.fin_cf
            new_cash = cash + op_cf + inv_cf + fin_cf
            # borrow if below minimum
            borrow = 0.0
            if new_cash < MIN_CASH:
                borrow = MIN_CASH - new_cash
                new_cash = MIN_CASH
                new_debt = debt + borrow
            else:
                new_debt = debt
            avg_cash = (cash + new_cash) / 2.0
            avg_debt = (debt + new_debt) / 2.0
            new_int_inc = CASH_RATE * avg_cash
            new_int_exp = INT_RATE * avg_debt
            if abs(new_int_inc - int_inc) < TOL and abs(new_int_exp - int_exp) < TOL:
                int_inc, int_exp = new_int_inc, new_int_exp
                break
            int_inc, int_exp = new_int_inc, new_int_exp
        else:
            raise RuntimeError(f"circularity solver did not converge at {pe}")

        out[pe] = {
            "revenue": rev, "cost_of_revenue": cor, "sales_marketing": sm,
            "research_development": rd, "general_admin": ga,
            "operating_income": op, "interest_income": int_inc,
            "interest_expense": int_exp, "net_income": ni,
            "op_cash_flow": op_cf, "inv_cash_flow": inv_cf, "fin_cash_flow": fin_cf,
            "cash_equivalents": new_cash, "long_term_debt": new_debt,
            "accounts_receivable": new_ar, "accounts_payable": new_ap,
            "deferred_revenue": new_defrev,
        }
        cash, debt, ar, ap, defrev = new_cash, new_debt, new_ar, new_ap, new_defrev
    return out


def validate_cf_model(a: Actuals, bt: BSTrends) -> dict:
    """Backtest-lite: implied op CF for the last actual quarter vs actual."""
    qs = a.period_end
    pe = qs[-1]
    prev = qs[-2]
    ni = a.net_income[pe]
    rev, prev_rev = a.revenue[pe], a.revenue[prev]
    cor, prev_cor = a.cost_of_revenue[pe], a.cost_of_revenue[prev]
    ar = bt.ar_ratio * rev
    prev_ar = bt.ar_ratio * prev_rev
    ap = bt.ap_ratio * cor
    prev_ap = bt.ap_ratio * prev_cor
    defrev = bt.defrev_ratio * rev
    prev_defrev = bt.defrev_ratio * prev_rev
    implied = (ni + bt.da + bt.sbc - (ar - prev_ar) + (ap - prev_ap)
               + (defrev - prev_defrev))
    return {"implied": implied, "actual": a.op_cf[pe],
            "err_pct": 100.0 * (implied - a.op_cf[pe]) / a.op_cf[pe]}


def main():
    con = duckdb.connect(DB, read_only=True)
    a = load_actuals(con)
    # attach cash + op_cf from financials
    rows = con.execute("""
        SELECT period_end, cash_equivalents, op_cash_flow
        FROM financials_quarterly ORDER BY period_end
    """).fetchall()
    a.cash = {r[0]: r[1] for r in rows}
    a.op_cf = {r[0]: r[2] for r in rows}
    bt = estimate_bs_trends(con)
    con.close()

    v = validate_cf_model(a, bt)
    err = abs(v["err_pct"])
    verdict = ("PASS" if err <= CF_PASS_PCT else
               "WARN" if err <= CF_WARN_PCT else "FAIL")
    print(f"CF model check (last actual {a.period_end[-1]}): implied op CF "
          f"{v['implied']:,.0f} vs actual {v['actual']:,.0f} "
          f"({v['err_pct']:+.1f}%) -> {verdict} "
          f"(threshold: PASS <= {CF_PASS_PCT:.0f}%, WARN <= {CF_WARN_PCT:.0f}%)")

    t = estimate_trends(a)
    base = project(a, t)
    stmts = build_statements(a, base, bt, eff_tax_rate=t.eff_tax_rate)

    print(f"\n=== 3-statement projection (base) ===")
    hdr = f"{'metric':<20}" + "".join(f"{str(pe)[:7]:>12}" for pe in base.periods)
    print(hdr)
    for m in ["revenue", "operating_income", "interest_income", "interest_expense",
              "net_income", "op_cash_flow", "inv_cash_flow", "fin_cash_flow",
              "cash_equivalents", "long_term_debt"]:
        print(f"{m:<20}" + "".join(f"{stmts[pe][m]:>12,.0f}" for pe in base.periods))

    with open(OUT_DIR / "statements_base.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["period_end", "metric", "value"])
        for pe in base.periods:
            for m, val in stmts[pe].items():
                w.writerow([pe.isoformat(), m, round(val, 1)])
    print(f"\nSaved {OUT_DIR / 'statements_base.csv'}")


if __name__ == "__main__":
    main()