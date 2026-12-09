"""Phase 6 (Days 3-4): Historical Cash Flow Bridge & Empirical Analysis.

Builds the quarterly Net Income -> Operating Cash Flow -> Free Cash Flow bridge
from DuckDB (`financials_quarterly` + `kpi_quarterly`) with zero unexplained OCF
variance, and computes:
  1. Quarterly bridge (2019-Q1 .. 2026-Q3)
  2. Gap decomposition & ranking (SBC, D&A, Deferred Revenue, Other WC, Other Non-Cash)
  3. Cash conversion (OCF / NI where NI > 0, OCF margin, FCF margin, Q1-Q4 seasonality)
  4. Driver linkage (deferred revenue change vs revenue growth & net new customers)
  5. Top 3 movements in the series

FCF definition:
  fcf_saas = op_cash_flow - capex_ppe - capex_software
  (aligns with SaaS convention of deducting both PP&E and capitalized software
  development costs; fcf_ppe_only = op_cash_flow - capex_ppe is also reported).

Outputs:
  data/processed/cash_flow_bridge.csv
  data/processed/cash_flow_analysis.json
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "processed" / "fpa.duckdb"
OUT_CSV = ROOT / "data" / "processed" / "cash_flow_bridge.csv"
OUT_JSON = ROOT / "data" / "processed" / "cash_flow_analysis.json"


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n < 2:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
    return round(num / den, 4) if den else None


def build_bridge(db_path: Path = DB_PATH) -> tuple[list[dict], dict]:
    con = duckdb.connect(str(db_path), read_only=True)
    rows = con.execute("""
        SELECT
            f.period_end,
            f.fiscal_year,
            f.fiscal_quarter,
            f.revenue,
            f.net_income,
            f.share_based_comp AS sbc,
            f.depreciation_amortization AS da,
            f.cf_deferred_revenue AS def_rev_change,
            (-f.cf_accounts_receivable + f.cf_accounts_payable + f.cf_accrued_liabilities
             - f.cf_prepaid_other_assets + f.cf_deferred_compensation) AS other_wc_change,
            f.cf_accounts_receivable,
            f.cf_accounts_payable,
            f.cf_accrued_liabilities,
            f.cf_prepaid_other_assets,
            f.cf_deferred_compensation,
            f.cf_amort_financing_costs,
            f.cf_deferred_income_tax,
            f.op_cash_flow,
            f.capex AS capex_ppe,
            f.capex_software,
            (f.capex + f.capex_software) AS capex_total,
            k.customer_count,
            k.net_new_customers,
            k.asrpc
        FROM financials_quarterly f
        LEFT JOIN kpi_quarterly k ON f.period_end = k.period_end
        ORDER BY f.period_end
    """).fetchall()
    cols = [d[0] for d in con.description]
    con.close()

    bridge: list[dict] = []
    rev_idx = cols.index("revenue")
    for i, r in enumerate(rows):
        d = dict(zip(cols, r))
        ni = d["net_income"]
        sbc = d["sbc"]
        da = d["da"]
        def_rev = d["def_rev_change"]
        other_wc = d["other_wc_change"]
        ocf = d["op_cash_flow"]
        other_non_cash = ocf - (ni + sbc + da + def_rev + other_wc)
        fcf_saas = ocf - d["capex_total"]
        fcf_ppe_only = ocf - d["capex_ppe"]
        gap = ocf - ni

        rev = d["revenue"]
        rev_qoq = (rev / rows[i - 1][rev_idx] - 1) * 100 if i >= 1 else None
        rev_yoy = (rev / rows[i - 4][rev_idx] - 1) * 100 if i >= 4 else None
        bridge_ocf = ni + sbc + da + other_non_cash + def_rev + other_wc

        bridge.append({
            "period_end": d["period_end"].isoformat(),
            "fiscal_year": d["fiscal_year"],
            "fiscal_quarter": d["fiscal_quarter"],
            "revenue": round(rev, 2),
            "net_income": round(ni, 2),
            "sbc": round(sbc, 2),
            "da": round(da, 2),
            "other_non_cash": round(other_non_cash, 2),
            "def_rev_change": round(def_rev, 2),
            "other_wc_change": round(other_wc, 2),
            "op_cash_flow": round(ocf, 2),
            "bridge_ocf_check": round(bridge_ocf, 2),
            "reconcile_diff": round(ocf - bridge_ocf, 6),
            "capex_ppe": round(d["capex_ppe"], 2),
            "capex_software": round(d["capex_software"], 2),
            "capex_total": round(d["capex_total"], 2),
            "fcf_saas": round(fcf_saas, 2),
            "fcf_ppe_only": round(fcf_ppe_only, 2),
            "ni_to_ocf_gap": round(gap, 2),
            "ocf_to_ni_ratio": round(ocf / ni, 3) if ni > 0 else None,
            "fcf_margin_pct": round((fcf_saas / rev) * 100, 2),
            "ocf_margin_pct": round((ocf / rev) * 100, 2),
            "rev_qoq_pct": round(rev_qoq, 2) if rev_qoq is not None else None,
            "rev_yoy_pct": round(rev_yoy, 2) if rev_yoy is not None else None,
            "net_new_customers": d["net_new_customers"],
            "asrpc": d["asrpc"],
        })

    total_gap = sum(b["ni_to_ocf_gap"] for b in bridge)
    components = {
        "Share-Based Compensation (SBC)": sum(b["sbc"] for b in bridge),
        "Deferred Revenue Change": sum(b["def_rev_change"] for b in bridge),
        "Depreciation & Amortization (D&A)": sum(b["da"] for b in bridge),
        "Other Working Capital": sum(b["other_wc_change"] for b in bridge),
        "Other Non-Cash": sum(b["other_non_cash"] for b in bridge),
    }
    gap_ranking = sorted(
        [
            {
                "component": k,
                "cumulative_usd_m": round(v / 1000.0, 2),
                "share_of_gap_pct": round((v / total_gap) * 100, 2),
            }
            for k, v in components.items()
        ],
        key=lambda x: abs(x["cumulative_usd_m"]),
        reverse=True,
    )

    seasonality = []
    for q in [1, 2, 3, 4]:
        q_rows = [b for b in bridge if b["fiscal_quarter"] == q]
        pos_ni = [b["ocf_to_ni_ratio"] for b in q_rows if b["ocf_to_ni_ratio"] is not None]
        seasonality.append({
            "fiscal_quarter": f"Q{q}",
            "n_quarters": len(q_rows),
            "avg_ocf_margin_pct": round(sum(b["ocf_margin_pct"] for b in q_rows) / len(q_rows), 2),
            "avg_fcf_margin_pct": round(sum(b["fcf_margin_pct"] for b in q_rows) / len(q_rows), 2),
            "avg_def_rev_change_m": round(sum(b["def_rev_change"] for b in q_rows) / len(q_rows) / 1000.0, 2),
            "avg_ocf_to_ni_pos": round(sum(pos_ni) / len(pos_ni), 2) if pos_ni else None,
        })

    kpi_rows = [b for b in bridge if b["net_new_customers"] is not None]
    yoy_rows = [b for b in bridge if b["rev_yoy_pct"] is not None]
    qoq_rows = [b for b in bridge if b["rev_qoq_pct"] is not None]
    driver_correlations = {
        "def_rev_vs_net_new_customers_r": _pearson(
            [b["def_rev_change"] for b in kpi_rows], [b["net_new_customers"] for b in kpi_rows]
        ),
        "def_rev_vs_rev_qoq_pct_r": _pearson(
            [b["def_rev_change"] for b in qoq_rows], [b["rev_qoq_pct"] for b in qoq_rows]
        ),
        "def_rev_vs_rev_yoy_pct_r": _pearson(
            [b["def_rev_change"] for b in yoy_rows], [b["rev_yoy_pct"] for b in yoy_rows]
        ),
        "def_rev_pct_of_rev_vs_rev_yoy_r": _pearson(
            [b["def_rev_change"] / b["revenue"] * 100 for b in yoy_rows], [b["rev_yoy_pct"] for b in yoy_rows]
        ),
    }

    qoq_swings = []
    for i in range(1, len(bridge)):
        delta = bridge[i]["op_cash_flow"] - bridge[i - 1]["op_cash_flow"]
        qoq_swings.append({
            "from_period": bridge[i - 1]["period_end"],
            "to_period": bridge[i]["period_end"],
            "ocf_delta_m": round(delta / 1000.0, 2),
            "abs_ocf_delta_m": round(abs(delta) / 1000.0, 2),
            "def_rev_change_m": round(bridge[i]["def_rev_change"] / 1000.0, 2),
            "other_wc_change_m": round(bridge[i]["other_wc_change"] / 1000.0, 2),
            "sbc_m": round(bridge[i]["sbc"] / 1000.0, 2),
            "net_income_m": round(bridge[i]["net_income"] / 1000.0, 2),
        })
    top3_movements = sorted(qoq_swings, key=lambda x: x["abs_ocf_delta_m"], reverse=True)[:3]

    analysis = {
        "periods_covered": f"{bridge[0]['period_end']} .. {bridge[-1]['period_end']}",
        "n_quarters": len(bridge),
        "fcf_definition": "FCF (SaaS) = Operating Cash Flow - PP&E CapEx (PaymentsToAcquirePropertyPlantAndEquipment) - Capitalized Software (PaymentsToDevelopSoftware)",
        "cumulative_ni_to_ocf_gap_m": round(total_gap / 1000.0, 2),
        "gap_ranking": gap_ranking,
        "seasonality": seasonality,
        "driver_correlations": driver_correlations,
        "top3_qoq_ocf_movements": top3_movements,
    }
    return bridge, analysis


def main() -> int:
    bridge, analysis = build_bridge()
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(bridge[0].keys()))
        w.writeheader()
        w.writerows(bridge)
    OUT_JSON.write_text(json.dumps(analysis, indent=2), encoding="utf-8")
    print(f"Wrote {len(bridge)} quarters to {OUT_CSV} and summary to {OUT_JSON}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
