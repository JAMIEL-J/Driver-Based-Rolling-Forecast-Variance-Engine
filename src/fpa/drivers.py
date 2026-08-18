"""Phase 2 driver model: revenue build from customer/ASRPC drivers.

Identity (validated against 2019-Q1..2026-Q2 PR disclosures, mean abs err
0.13%, max 0.54%, residual driven by PR $0.1M rounding):

    subscription_revenue_q = asrpc_q * (customers_{q-1} + customers_q)/2 / 4

i.e. HubSpot's disclosed ASRPC is *annualized* subscription revenue per
average customer. This is the load-bearing identity of the forecast:

    forecast sub_rev -> from forecast customers (net adds) + forecast ASRPC.

Per Path (a) decision (PHASE1_CONFIRMATION.md gap #2): net customer volume is
the customer-count driver; retention quality (NRR + dollar retention band) is
carried as a separate risk driver for scenario analysis — never a synthetic
gross-churn line.

Outputs:
    data/processed/forecast_base.csv     — base projection 2026-Q3..2027-Q2
    data/processed/forecast_scenarios.csv — net-add / ASRPC sensitivity bands
"""
from __future__ import annotations

import csv
import statistics
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
DB = str(ROOT / "data/processed/fpa.duckdb")
OUT_DIR = ROOT / "data/processed"
HORIZON = 4  # quarters: 2026-Q3 .. 2027-Q2
WINDOW = 4   # trailing quarters for trend estimation


@dataclass
class Actuals:
    period_end: list
    customers: dict  # period_end -> int
    net_adds: dict
    asrpc: dict
    nrr: dict
    sub_rev: dict
    services_rev: dict
    revenue: dict
    cost_of_revenue: dict
    sales_marketing: dict
    research_development: dict
    general_admin: dict
    operating_income: dict
    net_income: dict
    interest_expense: dict
    interest_income: dict
    eps_diluted: dict


@dataclass
class Trends:
    net_adds_mean: float
    net_adds_method: str          # 'ewma' | 'flat_mean' — documented choice
    asrpc_growth: float          # q/q growth, decimal
    services_pct_of_total: float
    cor_pct: float               # cost of revenue / revenue
    sm_pct: float
    rd_pct: float
    ga_pct: float
    net_interest: float          # $K per quarter
    eff_tax_rate: float          # decimal
    tax_method: str              # documented choice
    shares_implied: float        # trailing mean diluted shares
    opex_method: str = "ewma(lam=0.5) over full history"


@dataclass
class Projection:
    periods: list
    rows: dict = field(default_factory=dict)  # metric -> [values]
    metrics: list = field(default_factory=list)


def load_actuals(con: duckdb.DuckDBPyConnection, as_of=None) -> Actuals:
    """Load actuals through `as_of` (inclusive); None = full history."""
    rows = con.execute("""
        SELECT k.period_end, k.customer_count, k.net_new_customers, k.asrpc,
               k.nrr, k.subscription_revenue, k.services_revenue,
               f.revenue, f.cost_of_revenue, f.sales_marketing,
               f.research_development, f.general_admin, f.operating_income,
               f.net_income, f.interest_expense, f.interest_income, f.eps_diluted
        FROM kpi_quarterly k
        LEFT JOIN financials_quarterly f USING (period_end)
        WHERE k.period_end >= '2018-12-31'
          AND k.period_end <= COALESCE(?, DATE '9999-12-31')
        ORDER BY k.period_end
    """, [as_of]).fetchall()
    a = Actuals([], {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {})
    for r in rows:
        pe, cust, adds, asrpc, nrr, sub, svc, rev, cor, sm, rd, ga, oi, ni, \
                ie, ii, eps = r
        a.period_end.append(pe)
        a.customers[pe] = cust
        a.net_adds[pe] = adds
        a.asrpc[pe] = asrpc
        a.nrr[pe] = nrr
        a.sub_rev[pe] = sub
        a.services_rev[pe] = svc
        a.revenue[pe] = rev
        a.cost_of_revenue[pe] = cor
        a.sales_marketing[pe] = sm
        a.research_development[pe] = rd
        a.general_admin[pe] = ga
        a.operating_income[pe] = oi
        a.net_income[pe] = ni
        a.interest_expense[pe] = ie
        a.interest_income[pe] = ii
        a.eps_diluted[pe] = eps
    return a


def validate_identity(a: Actuals) -> dict:
    """asrpc x avg customers / 4 vs disclosed subscription revenue."""
    errs = []
    for i in range(1, len(a.period_end)):
        pe = a.period_end[i]
        if a.sub_rev[pe] is None or a.asrpc[pe] is None:
            continue
        prev = a.period_end[i - 1]
        if a.customers.get(prev) is None or a.customers[pe] is None:
            continue
        avg = (a.customers[prev] + a.customers[pe]) / 2.0
        implied = a.asrpc[pe] * avg / 4000.0  # $K
        errs.append(100.0 * (implied - a.sub_rev[pe]) / a.sub_rev[pe])
    return {
        "n": len(errs),
        "max_abs_pct": max(abs(e) for e in errs),
        "mean_abs_pct": statistics.fmean(abs(e) for e in errs),
    }


def ewma(values, lam: float = 0.5) -> float:
    """Exponentially weighted mean; lam = weight on the most recent value.

    lam=0.5 -> half-life of one quarter: the model responds to a slowdown
    (regime change) instead of averaging it away with a flat trailing mean.
    """
    w = 1.0
    total = 0.0
    wsum = 0.0
    for v in reversed(values):
        total += w * v
        wsum += w
        w *= (1 - lam)
    return total / wsum


def estimate_trends(a: Actuals, window: int = WINDOW,
                    ratio_method: str = "ewma") -> Trends:
    """Estimate trend parameters.

    ratio_method: how opex ratios, services % and net interest are
    estimated from history:
      'mean' — flat trailing-`window` mean (original Phase 2 behavior)
      'ewma' — exponentially weighted mean over the full history
               (lam=0.5, half-life 1 quarter). Same regime-shift argument
               that moved net adds off the flat mean: margin inflection
               (loss-adjacent ~0.2% to 4.75% actual in two quarters) is a
               bigger shift than the net-adds slowdown, so a flat mean
               would hide it. Validated against flat mean in
               scripts/validate_rolling.py (Gate B).
    """
    qs = a.period_end[-window:]
    def mean(d, key):
        vals = [d[p] for p in qs if d.get(p) is not None]
        return statistics.fmean(vals) if vals else 0.0

    # ASRPC q/q growth over trailing window
    growth = []
    for i in range(len(a.period_end) - window, len(a.period_end)):
        pe, prev = a.period_end[i], a.period_end[i - 1]
        if a.asrpc.get(pe) and a.asrpc.get(prev):
            growth.append(a.asrpc[pe] / a.asrpc[prev] - 1.0)
    asrpc_g = statistics.fmean(growth) if growth else 0.0

    rev_mean = mean(a.revenue, None)
    shares = [a.revenue[p] / a.eps_diluted[p] / 1000.0
              for p in qs if a.revenue.get(p) and a.eps_diluted.get(p)]
    # eps is USD/share, revenue $K -> shares in millions
    shares_m = None
    if shares:
        shares_m = statistics.fmean(shares)

    # ---- net adds: EWMA (responds to the 2026-Q2 slowdown; a flat trailing
    # mean would silently assume reversion to the pre-slowdown trend).
    adds_series = [a.net_adds[p] for p in a.period_end if a.net_adds.get(p)]
    net_adds = ewma(adds_series, lam=0.5)

    if ratio_method == "ewma":
        def ratio_est(num, den):
            s = [num[p] / den[p] for p in a.period_end
                 if num.get(p) is not None and den.get(p)]
            return ewma(s, lam=0.5) if s else 0.0
        net_interest_series = [
            (a.interest_income.get(p) or 0.0) - (a.interest_expense.get(p) or 0.0)
            for p in a.period_end
        ]
        net_interest = ewma(net_interest_series, lam=0.5)
        opex_method = "ewma(lam=0.5) over full history"
    else:
        def ratio_est(num, den):
            return mean(num, None) / rev_mean if rev_mean else 0.0
        net_interest = mean(a.interest_income, None) - mean(a.interest_expense, None)
        opex_method = f"flat trailing-{window}Q mean"

    # ---- effective tax rate: median of the last 4 quarters with positive
    # pre-tax income (profitability history traced in
    # scripts/trace_profitability.py: brief 2024-Q3/Q4 window, losses
    # 2025-Q1/Q2, sustained profitability from 2025-Q3), with a systematic
    # outlier rule: |rate - median| > 10pp -> exclude, re-median.
    # (Discrete items: 2024-Q4 50.6%, 2025-Q3 35.1%.)
    rates = []
    for i in range(len(a.period_end) - 1, -1, -1):
        pe = a.period_end[i]
        oi, ni = a.operating_income.get(pe), a.net_income.get(pe)
        ie = a.interest_expense.get(pe) or 0.0
        ii = a.interest_income.get(pe) or 0.0
        if oi is not None and ni is not None:
            pre_tax = oi + ii - ie
            if pre_tax > 0:
                rates.append((pre_tax - ni) / pre_tax)
        if len(rates) >= 4:
            break
    eff_tax = statistics.median(rates) if rates else 0.0
    clean = [r for r in rates if abs(r - eff_tax) <= 0.10]
    if clean and len(clean) < len(rates):
        eff_tax = statistics.median(clean)
    if not rates:
        # no profitable quarters in the window (as-of dates before the
        # GAAP-profitability turn); documented fallback: US statutory 21%
        eff_tax = 0.21
        tax_method = (f"fallback: no profitable quarters in window, "
                      f"US statutory 21.0% (THIN — see PHASE2_CONFIRMATION.md)")
    else:
        tax_method = (f"median of last {len(rates)} profitable quarters "
                      f"({len(clean)} after ±10pp outlier rule) -> "
                      f"{eff_tax*100:.1f}% (THIN sample — see "
                      f"PHASE2_CONFIRMATION.md)")

    return Trends(
        net_adds_mean=net_adds,
        net_adds_method="ewma(lam=0.5)",
        asrpc_growth=asrpc_g,
        services_pct_of_total=ratio_est(a.services_rev, a.revenue),
        cor_pct=ratio_est(a.cost_of_revenue, a.revenue),
        sm_pct=ratio_est(a.sales_marketing, a.revenue),
        rd_pct=ratio_est(a.research_development, a.revenue),
        ga_pct=ratio_est(a.general_admin, a.revenue),
        net_interest=net_interest,
        eff_tax_rate=eff_tax,
        tax_method=tax_method,
        shares_implied=shares_m,
        opex_method=opex_method,
    )


def project(a: Actuals, t: Trends, horizon: int = HORIZON) -> Projection:
    """Project customers -> sub revenue (identity) -> total -> opex -> net income."""
    last_pe = a.period_end[-1]
    cust = a.customers[last_pe]
    asrpc = a.asrpc[last_pe]
    p = Projection(periods=[])
    metrics = ["customers", "net_adds", "asrpc", "sub_rev", "services_rev",
               "revenue", "cost_of_revenue", "sales_marketing",
               "research_development", "general_admin", "operating_income",
               "net_income"]
    p.metrics = metrics
    for m in metrics:
        p.rows[m] = []

    from datetime import date
    y, m_q = last_pe.year, last_pe.month + 3
    if m_q > 12:
        y, m_q = y + 1, 3
    for _ in range(horizon):
        pe_day = 30 if m_q in (6, 9) else 31
        pe = date(y, m_q, pe_day)
        p.periods.append(pe)
        adds = round(t.net_adds_mean)
        cust_new = cust + adds
        asrpc_new = asrpc * (1 + t.asrpc_growth)
        avg_cust = (cust + cust_new) / 2.0
        # validated identity; /4000 converts $ -> $K (asrpc USD x avg customers)
        sub_rev = asrpc_new * avg_cust / 4000.0
        services = sub_rev * t.services_pct_of_total / (1 - t.services_pct_of_total)
        # services modeled as % of TOTAL revenue: total = sub / (1 - svc_pct)
        total = sub_rev + services
        cor = total * t.cor_pct
        sm = total * t.sm_pct
        rd = total * t.rd_pct
        ga = total * t.ga_pct
        op = total - cor - sm - rd - ga
        pre_tax = op + t.net_interest
        ni = pre_tax * (1 - t.eff_tax_rate)
        p.rows["customers"].append(cust_new)
        p.rows["net_adds"].append(adds)
        p.rows["asrpc"].append(round(asrpc_new, 1))
        p.rows["sub_rev"].append(sub_rev)
        p.rows["services_rev"].append(services)
        p.rows["revenue"].append(total)
        p.rows["cost_of_revenue"].append(cor)
        p.rows["sales_marketing"].append(sm)
        p.rows["research_development"].append(rd)
        p.rows["general_admin"].append(ga)
        p.rows["operating_income"].append(op)
        p.rows["net_income"].append(ni)
        cust, asrpc = cust_new, asrpc_new
        m_q += 3
        if m_q > 12:
            m_q = 3
            y += 1
    return p


def scenarios(a: Actuals, t: Trends, base: Projection) -> dict:
    """Named regime scenarios + sensitivity bands.

    Named scenarios answer the 2026-Q2 slowdown question explicitly:
      slowdown_persists  — 6,988 is the new baseline (trend continuation)
      reversion_to_trend — net adds return to the pre-slowdown 4Q mean
    Sensitivity bands bracket the base for the variance engine.
    """
    import copy
    out = {}
    # named regime scenarios
    t2 = copy.deepcopy(t)
    t2.net_adds_mean = 7_000.0
    t2.net_adds_method = "scenario: slowdown persists (6,988 baseline)"
    out["slowdown_persists"] = project(a, t2)
    t2 = copy.deepcopy(t)
    t2.net_adds_mean = 10_300.0
    t2.net_adds_method = "scenario: reversion to pre-slowdown trend"
    out["reversion_to_trend"] = project(a, t2)
    # sensitivity bands
    net_add_deltas = [-1500, -750, 750, 1500]
    asrpc_deltas = [-0.003, -0.0015, 0.0015, 0.003]
    for delta in net_add_deltas:
        t2 = copy.deepcopy(t)
        t2.net_adds_mean = max(0.0, t.net_adds_mean + delta)
        out[f"net_adds{delta:+d}"] = project(a, t2)
    for delta in asrpc_deltas:
        t2 = copy.deepcopy(t)
        t2.asrpc_growth = t.asrpc_growth + delta
        out[f"asrpc_g{delta:+.4f}"] = project(a, t2)
    return out


def print_projection(p: Projection, label: str = "BASE"):
    print(f"\n=== {label} projection ===")
    hdr = f"{'metric':<20}" + "".join(f"{str(pe)[:7]:>12}" for pe in p.periods)
    print(hdr)
    for m in p.metrics:
        vals = p.rows[m]
        print(f"{m:<20}" + "".join(f"{v:>12,.0f}" if isinstance(v, (int, float))
                                   else f"{str(v):>12}" for v in vals))


def save_csv(p: Projection, path: str, label: str = "base"):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["metric", "scenario", "period_end", "value"])
        for i, pe in enumerate(p.periods):
            for m in p.metrics:
                w.writerow([m, label, pe.isoformat(), p.rows[m][i]])


def save_scenarios(sc: dict, path: str):
    """Write the full scenario fan (base + named + sensitivity bands).

    Must be a single write pass: opening the file in write mode per
    scenario would truncate it on every iteration, leaving only the last
    scenario on disk (the fan would silently collapse to one line).
    """
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["metric", "scenario", "period_end", "value"])
        for name, p in sc.items():
            for i, pe in enumerate(p.periods):
                for m in p.metrics:
                    w.writerow([m, name, pe.isoformat(), p.rows[m][i]])


def main():
    con = duckdb.connect(DB, read_only=True)
    a = load_actuals(con)
    con.close()

    ident = validate_identity(a)
    print(f"Identity validation: n={ident['n']}, max abs err {ident['max_abs_pct']:.2f}%, "
          f"mean abs err {ident['mean_abs_pct']:.2f}%")

    t = estimate_trends(a)
    print(f"Trends: net_adds={t.net_adds_mean:.0f} [{t.net_adds_method}], "
          f"asrpc_growth={t.asrpc_growth*100:.2f}%/q (flat 4Q mean), "
          f"svc%={t.services_pct_of_total*100:.2f}%")
    print(f"  opex %rev: cor={t.cor_pct*100:.1f} sm={t.sm_pct*100:.1f} "
          f"rd={t.rd_pct*100:.1f} ga={t.ga_pct*100:.1f}")
    print(f"  tax: {t.tax_method}")

    base = project(a, t)
    print_projection(base)
    save_csv(base, str(OUT_DIR / "forecast_base.csv"))

    sc = scenarios(a, t, base)
    fan = {"base": base, **sc}
    save_scenarios(fan, str(OUT_DIR / "forecast_scenarios.csv"))
    print(f"\nScenario revenue (quarterly, $K):")
    for name, p in fan.items():
        revs = p.rows["revenue"]
        print(f"  {name:<22} {revs[0]:>12,.0f} {revs[1]:>12,.0f} {revs[2]:>12,.0f} {revs[3]:>12,.0f}")


if __name__ == "__main__":
    main()