"""Phase 6 (Day 1): Audit SEC EDGAR XBRL cash flow tags for HubSpot (CIK 1404655)."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CF_JSON = ROOT / "data" / "raw" / "companyfacts_CIK0001404655.json"
OUT_CSV = ROOT / "data" / "processed" / "cf_tag_audit.csv"

AUDIT_TAGS = [
    ("net_income", "NetIncomeLoss", "Included in PRD; primary net income"),
    ("sbc", "ShareBasedCompensation", "Included in PRD; non-cash add-back"),
    ("da", "DepreciationDepletionAndAmortization", "Included in PRD; non-cash add-back"),
    ("cf_deferred_revenue_prd", "IncreaseDecreaseInDeferredRevenue", "MISSING post-2019; replaced by ContractWithCustomerLiability"),
    ("cf_deferred_revenue", "IncreaseDecreaseInContractWithCustomerLiability", "Replacement for DeferredRevenue; 31/31 quarters"),
    ("cf_accounts_receivable", "IncreaseDecreaseInAccountsReceivable", "Included in PRD; asset-change sign (subtract in OCF)"),
    ("cf_accounts_payable", "IncreaseDecreaseInAccountsPayable", "Supporting WC tag; 31/31 quarters"),
    ("cf_accrued_liabilities", "IncreaseDecreaseInAccruedLiabilitiesAndOtherOperatingLiabilities", "Supporting WC tag; 31/31 quarters"),
    ("cf_prepaid_other_assets", "IncreaseDecreaseInPrepaidDeferredExpenseAndOtherAssets", "Supporting WC tag; asset-change sign (subtract in OCF)"),
    ("cf_deferred_compensation", "IncreaseDecreaseInDeferredCompensation", "Deferred commissions net change; 31/31 quarters"),
    ("cf_amort_sales_commissions", "AmortizationOfDeferredSalesCommissions", "Footnote disclosure; minor $0.1M rounding in 2019/2021/2022"),
    ("cf_amort_financing_costs", "AmortizationOfFinancingCostsAndDiscounts", "Non-cash add-back; 31/31 quarters"),
    ("cf_deferred_income_tax", "DeferredIncomeTaxExpenseBenefit", "Non-cash deferred tax; 31/31 quarters"),
    ("cf_lease_liability", "IncreaseDecreaseInOperatingLeaseLiability", "PARTIAL SERIES (5 quarters 2023Q1-2024Q3); roll into other"),
    ("op_cash_flow", "NetCashProvidedByUsedInOperatingActivities", "Included in PRD; reported OCF"),
    ("capex", "PaymentsToAcquirePropertyPlantAndEquipment", "Included in PRD; PP&E CapEx"),
    ("capex_software", "PaymentsToDevelopSoftware", "Discovered; capitalized software dev costs (used in HubSpot FCF)"),
]


def run_audit(cf_path: Path = CF_JSON, out_csv: Path = OUT_CSV) -> list[dict]:
    data = json.loads(cf_path.read_text(encoding="utf-8"))
    gaap = data["facts"]["us-gaap"]
    rows = []
    for col, tag, note in AUDIT_TAGS:
        td = gaap.get(tag, {})
        usd = td.get("units", {}).get("USD", [])
        recent = [e for e in usd if e.get("end", "") >= "2019-01-01" and e.get("form") in ("10-Q", "10-K")]
        ends = sorted({e["end"] for e in recent})
        forms = sorted({e.get("form") for e in recent})
        rows.append({
            "column_name": col,
            "xbrl_tag": tag,
            "entries_2019_plus": len(recent),
            "quarter_ends_covered": len(ends),
            "first_end": ends[0] if ends else "",
            "last_end": ends[-1] if ends else "",
            "forms": ",".join(forms),
            "status": "OK" if len(ends) == 31 else ("MISSING" if len(ends) == 0 else "PARTIAL"),
            "notes": note,
        })
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return rows


if __name__ == "__main__":
    results = run_audit()
    for r in results:
        print(f"{r['status']:7s} | {r['column_name']:26s} | {r['quarter_ends_covered']:2d}/31 | {r['xbrl_tag']}")
    sys.exit(0)
