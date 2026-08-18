"""Phase 4: variance decomposition (core FP&A deliverable).

For every (as_of, forecast period) pair in the rolling history where the
actual has landed, decompose the forecast gap by driver — not a single
aggregate delta:

  Revenue line (skill: price/volume/mix):
    volume   = (actual avg customers - forecast avg customers) x forecast ASRPC / 4000
    price    = (actual ASRPC - forecast ASRPC) x actual avg customers / 4000
    mix      = services gap due to services-% miss (at actual sub revenue)
    residual = second-order services effect (svc% applied to the sub gap)
    volume + price + mix + residual == revenue gap (exact)

  Net income line (directional only — see noise floor):
    revenue_effect = revenue gap x (1 - forecast opex ratio)
    opex_effect    = actual revenue x (forecast ratio - actual ratio)
    interest_effect= net interest miss at forecast tax rate
    tax_effect     = actual pre-tax x (forecast rate - actual rate)
    sum == net income gap (exact when actual pre-tax > 0)

Noise floor (pinned in data/processed/forecast_error_metrics.json, see
PHASE3_CONFIRMATION.md): a driver contribution with |c| < E[line][horizon]
x |forecast| is "indistinguishable from noise" — reported, not ranked.

Outputs:
    data/processed/variance_decomposition.csv
    data/processed/driver_bias.csv
"""
from __future__ import annotations

import csv
import json
import statistics
import sys
from pathlib import Path

import duckdb

from fpa.drivers import estimate_trends, load_actuals

ROOT = Path(__file__).resolve().parents[2]
DB = str(ROOT / "data/processed/fpa.duckdb")
ROLLING = ROOT / "data/processed/rolling_forecasts.csv"
METRICS_JSON = ROOT / "data/processed/forecast_error_metrics.json"
OUT_DECOMP = ROOT / "data/processed/variance_decomposition.csv"
OUT_BIAS = ROOT / "data/processed/driver_bias.csv"

REV_METRICS = ["customers", "asrpc", "sub_rev", "services_rev", "revenue",
               "cost_of_revenue", "sales_marketing", "research_development",
               "general_admin", "operating_income", "net_income"]


def load_rolling_base() -> dict:
    """(as_of, period_end) -> {metric: value} for scenario == 'base'."""
    from datetime import date
    out = {}
    with open(ROLLING, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["scenario"] != "base":
                continue
            as_of = date.fromisoformat(r["as_of"])
            pe = date.fromisoformat(r["period_end"])
            out.setdefault((as_of, pe), {})[r["metric"]] = float(r["value"])
    return out


def load_noise_floor() -> dict:
    with open(METRICS_JSON, encoding="utf-8") as f:
        d = json.load(f)
    return {m: {int(h): v for h, v in hs.items()}
            for m, hs in d["mean_abs_pct_by_horizon"].items()}


def prev_period(pe):
    from datetime import date
    y, m = pe.year, pe.month - 3
    if m < 1:
        y, m = y - 1, m + 12
    return date(y, m, 30 if m in (6, 9) else 31)


def decompose(f, a, t, h, E):
    """f: forecast metric dict; a: actual metric dict; t: Trends at as_of."""
    # ---- revenue line: price/volume/mix (skill section 2)
    f_avg = (a["cust_prev"] + f["customers"]) / 2.0
    a_avg = (a["cust_prev"] + a["customers"]) / 2.0
    volume = (a_avg - f_avg) * f["asrpc"] / 4000.0
    price = (a["asrpc"] - f["asrpc"]) * a_avg / 4000.0
    f_svc = f["services_rev"] / f["revenue"]
    mix = a["services_rev"] - a["sub_rev"] * f_svc / (1 - f_svc)
    residual = (a["revenue"] - f["revenue"]) - volume - price - mix
    rev_gap = a["revenue"] - f["revenue"]

    # ---- net income line (directional only)
    f_ratios = (f["cost_of_revenue"] + f["sales_marketing"]
                + f["research_development"] + f["general_admin"]) / f["revenue"]
    a_ratios = (a["cost_of_revenue"] + a["sales_marketing"]
                + a["research_development"] + a["general_admin"]) / a["revenue"]
    rev_effect = rev_gap * (1 - f_ratios)
    opex_effect = a["revenue"] * (f_ratios - a_ratios)
    f_pre = f["operating_income"] + t.net_interest
    a_pre = a["operating_income"] + a["interest_income"] - a["interest_expense"]
    ni_gap = a["net_income"] - f["net_income"]
    if a_pre > 0:
        t_a = (a_pre - a["net_income"]) / a_pre
        pre_gap_effect = (a_pre - f_pre) * (1 - t.eff_tax_rate)
        interest_effect = pre_gap_effect - rev_effect - opex_effect
        tax_effect = a_pre * (t.eff_tax_rate - t_a)
        check = rev_effect + opex_effect + interest_effect + tax_effect - ni_gap
        ni_drivers = [("revenue_effect", rev_effect),
                      ("opex_effect", opex_effect),
                      ("interest_effect", interest_effect),
                      ("tax_effect", tax_effect)]
        ni_note = f"reconciles to {check:+.1f} (should be ~0)"
    else:
        ni_drivers = [("revenue_effect", rev_effect),
                      ("opex_effect", opex_effect)]
        ni_note = "tax split not meaningful (actual pre-tax <= 0, loss quarter)"

    rev_drivers = [("volume", volume), ("price", price), ("mix", mix),
                   ("residual", residual)]
    return rev_drivers, ni_drivers, ni_note, rev_gap, ni_gap


def main():
    con = duckdb.connect(DB, read_only=True)
    full = load_actuals(con)
    fcast = load_rolling_base()
    E = load_noise_floor()

    # group forecast periods per as_of, ordered
    by_asof = {}
    for (as_of, pe) in fcast:
        by_asof.setdefault(as_of, []).append(pe)
    for k in by_asof:
        by_asof[k].sort()

    rows = []
    for as_of in sorted(by_asof):
        a = load_actuals(con, as_of=as_of)
        t = estimate_trends(a)
        for h, pe in enumerate(by_asof[as_of], start=1):
            f = fcast[(as_of, pe)]
            if full.revenue.get(pe) is None:
                continue  # actual has not landed yet
            prev = prev_period(pe)
            actual = {
                "cust_prev": full.customers.get(prev),
                "customers": full.customers[pe],
                "asrpc": full.asrpc[pe],
                "sub_rev": full.sub_rev[pe],
                "services_rev": full.services_rev[pe],
                "revenue": full.revenue[pe],
                "cost_of_revenue": full.cost_of_revenue[pe],
                "sales_marketing": full.sales_marketing[pe],
                "research_development": full.research_development[pe],
                "general_admin": full.general_admin[pe],
                "operating_income": full.operating_income[pe],
                "net_income": full.net_income[pe],
                "interest_income": full.interest_income[pe] or 0.0,
                "interest_expense": full.interest_expense[pe] or 0.0,
            }
            rev_drivers, ni_drivers, ni_note, rev_gap, ni_gap = \
                decompose(f, actual, t, h, E)
            # E is stored as a percentage (e.g. 1.23 = 1.23%) -> /100
            floor_rev = E["revenue"][h] / 100.0 * abs(f["revenue"])
            floor_ni = E["net_income"][h] / 100.0 * abs(f["net_income"])
            for line, drivers, floor in (("revenue", rev_drivers, floor_rev),
                                         ("net_income", ni_drivers, floor_ni)):
                for name, c in drivers:
                    status = "signal" if abs(c) >= floor else "noise"
                    rows.append({
                        "as_of": as_of, "period_end": str(pe),
                        "horizon": h, "line": line, "driver": name,
                        "contribution": round(c, 1),
                        "pct_of_forecast": round(100.0 * c / f[line], 2),
                        "floor": round(floor, 1), "status": status,
                    })
            rows[-1]["note"] = ni_note if line == "net_income" else ""
    con.close()

    with open(OUT_DECOMP, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["as_of", "period_end", "horizon",
                                           "line", "driver", "contribution",
                                           "pct_of_forecast", "floor",
                                           "status", "note"])
        w.writeheader()
        w.writerows(rows)
    print(f"Saved {len(rows)} rows -> {OUT_DECOMP}")

    # ---- systematic bias per driver (skill section 5: MAPE + signed bias)
    bias_rows = []
    for m in ["customers", "asrpc", "revenue", "net_income"]:
        pairs = []
        for (as_of, pe), f in fcast.items():
            if full.revenue.get(pe) is None:
                continue
            a_val = getattr(full, m).get(pe)
            if a_val:
                pairs.append((f[m], a_val))
        if not pairs:
            continue
        mape = statistics.fmean(abs(a - f) / abs(a) for f, a in pairs)
        bias = statistics.fmean(a - f for f, a in pairs)
        mean_abs_actual = statistics.fmean(abs(a) for f, a in pairs)
        bias_rows.append({
            "driver": m, "n": len(pairs),
            "mape_pct": round(100.0 * mape, 2),
            "bias": round(bias, 1),
            # % of mean |actual| — net income has negative quarters, so a
            # signed mean would distort the denominator
            "bias_pct_of_avg_abs_actual": round(100.0 * bias / mean_abs_actual, 2),
        })
    with open(OUT_BIAS, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["driver", "n", "mape_pct",
                                           "bias", "bias_pct_of_avg_abs_actual"])
        w.writeheader()
        w.writerows(bias_rows)
    print(f"Saved {len(bias_rows)} rows -> {OUT_BIAS}")

    # ---- findings: revenue driver contributions (signal-only) + bias
    print("\n=== revenue driver contributions (mean abs $K/quarter) ===")
    for driver in ["volume", "price", "mix", "residual"]:
        sig = [r for r in rows if r["line"] == "revenue"
               and r["driver"] == driver and r["status"] == "signal"]
        all_ = [r for r in rows if r["line"] == "revenue"
                and r["driver"] == driver]
        print(f"  {driver:<10} all {statistics.fmean(abs(r['contribution']) for r in all_):>9,.0f}"
              f"  signal-only {statistics.fmean(abs(r['contribution']) for r in sig) if sig else 0:>9,.0f}"
              f"  ({len(sig)}/{len(all_)} quarters signal)")
    print("\n=== net income driver contributions (mean abs $K/quarter) ===")
    for driver in ["revenue_effect", "opex_effect", "interest_effect", "tax_effect"]:
        sig = [r for r in rows if r["line"] == "net_income"
               and r["driver"] == driver and r["status"] == "signal"]
        all_ = [r for r in rows if r["line"] == "net_income"
                and r["driver"] == driver]
        print(f"  {driver:<16} all {statistics.fmean(abs(r['contribution']) for r in all_) if all_ else 0:>9,.0f}"
              f"  signal-only {statistics.fmean(abs(r['contribution']) for r in sig) if sig else 0:>9,.0f}"
              f"  ({len(sig)}/{len(all_)} quarters signal)")
    print("\n=== systematic bias (skill section 5) ===")
    for b in bias_rows:
        print(f"  {b['driver']:<12} MAPE {b['mape_pct']:>6.2f}%  "
              f"bias {b['bias']:>+10,.0f} "
              f"({b['bias_pct_of_avg_abs_actual']:+.2f}% of avg |actual|)")

    # bias by sample half — is the mis-forecast persistent or fading?
    # (plan Phase 4: "track which drivers are systematically mis-forecast over time")
    print("\n=== bias by sample half (first 31 vs last 31 pairs) ===")
    for m in ["customers", "asrpc", "revenue"]:
        pairs = []
        for (as_of, pe), f in fcast.items():
            if full.revenue.get(pe) is None:
                continue
            a_val = getattr(full, m).get(pe)
            if a_val:
                pairs.append((pe, as_of, f[m], a_val))
        pairs.sort()  # chronological by period end, ties by vantage
        half = len(pairs) // 2
        for label, chunk in (("first half", pairs[:half]), ("last half", pairs[half:])):
            if not chunk:
                continue
            bias = statistics.fmean(a - f for _, _, f, a in chunk)
            print(f"  {m:<12} {label}: bias {bias:>+10,.0f} "
                  f"({100.0*bias/statistics.fmean(a for _, _, f, a in chunk):+.2f}%)")
    return 0


if __name__ == "__main__":
    sys.exit(main())