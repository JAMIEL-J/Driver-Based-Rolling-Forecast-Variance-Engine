"""Phase 0 — Verify XBRL tag availability against the real Company Facts response.

Constraint #5 in GEMINI.md: the field list in the plan file is a best-guess,
not a confirmed list. This script reconciles every planned tag against the
actual `us-gaap` keys returned by the API, and reports quarterly data
availability for the core tags (Revenues, customer-related, etc.).

Usage:
    python scripts/phase0_data_acquisition/phase0_verify_tags.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE_PATH = ROOT / "data" / "raw" / "companyfacts_CIK0001404655.json"

# Tags from the locked plan (fpa-rolling-forecast-project-plan.md, Phase 1 checklist)
PLANNED_TAGS = {
    # Income statement
    "Revenues",
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "CostOfRevenue",
    "GrossProfit",
    "ResearchAndDevelopmentExpense",
    "SellingGeneralAndAdministrativeExpense",
    "OperatingIncomeLoss",
    "InterestExpense",
    "InterestIncomeExpenseNet",
    "NetIncomeLoss",
    "EarningsPerShareDiluted",
    # Balance sheet
    "CashAndCashEquivalentsAtCarryingValue",
    "ShortTermInvestments",
    "AccountsReceivableNetCurrent",
    "Assets",
    "AccountsPayableCurrent",
    "ContractWithCustomerLiabilityCurrent",
    "LongTermDebtNoncurrent",
    "StockholdersEquity",
    "Liabilities",
    # Cash flow
    "NetCashProvidedByUsedInOperatingActivities",
    "NetCashProvidedByUsedInInvestingActivities",
    "NetCashProvidedByUsedInFinancingActivities",
    "DepreciationDepletionAndAmortization",
    "ShareBasedCompensation",
}

# Tags that commonly appear under different names in real filings
ALTERNATES = {
    "RevenueFromContractWithCustomerExcludingAssessedTax": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
    ],
    "InterestExpense": ["InterestExpense", "InterestExpenseNonoperating"],
    "InterestIncomeExpenseNet": ["InterestIncomeExpenseNet", "InvestmentIncomeInterest"],
    "ContractWithCustomerLiabilityCurrent": [
        "ContractWithCustomerLiabilityCurrent",
        "DeferredRevenueCurrent",
    ],
    "LongTermDebtNoncurrent": ["LongTermDebtNoncurrent", "LongTermDebt"],
    "DepreciationDepletionAndAmortization": [
        "DepreciationDepletionAndAmortization",
        "DepreciationAmortizationAndAccretionNet",
    ],
}


def load() -> dict:
    return json.loads(CACHE_PATH.read_text(encoding="utf-8"))


def quarterly_entries(tag_data: dict) -> list[dict]:
    """Return the quarterly (10-Q) entries for a tag, most recent first."""
    out = []
    for unit, entries in tag_data.get("units", {}).items():
        for e in entries:
            if e.get("form") in ("10-Q", "10-K") and e.get("fp") is not None:
                out.append({**e, "unit": unit})
    # dedupe by (start, end, val) keeping the latest filing
    seen = {}
    for e in out:
        key = (e.get("start"), e.get("end"), e.get("val"))
        seen[key] = e
    return sorted(seen.values(), key=lambda e: e["end"], reverse=True)


def main() -> int:
    data = load()
    facts = data["facts"]
    dei = facts.get("dei", {})
    gaap = facts.get("us-gaap", {})

    print("=" * 72)
    print("PHASE 0 — TAG RECONCILIATION vs REAL API RESPONSE")
    print("=" * 72)

    # --- 1. Fiscal year end -------------------------------------------------
    print("\n[1] Fiscal year / reporting identity")
    for tag in ("EntityFiscalYearEnd", "DocumentFiscalYearFocus", "EntityCurrentReportingStatus"):
        td = dei.get(tag)
        if not td:
            continue
        for unit, entries in td.get("units", {}).items():
            if entries:
                latest = entries[-1]
                print(f"  dei:{tag} = {latest.get('val')}  (filed {latest.get('filed')})")

    # --- 2. Tag reconciliation ----------------------------------------------
    print("\n[2] Planned tag reconciliation (us-gaap)")
    missing = []
    for tag in sorted(PLANNED_TAGS):
        if tag in gaap:
            n_q = len(quarterly_entries(gaap[tag]))
            print(f"  [OK ] {tag:<60} {n_q:>3} quarterly entries")
        else:
            # try alternates
            found_alt = None
            for alt in ALTERNATES.get(tag, []):
                if alt in gaap:
                    found_alt = alt
                    break
            if found_alt:
                n_q = len(quarterly_entries(gaap[found_alt]))
                print(f"  [ALT] {tag:<60} -> use {found_alt} ({n_q} quarterly entries)")
            else:
                missing.append(tag)
                print(f"  [MISS] {tag:<60} NOT in API response")

    # --- 3. Quarterly coverage of core tags ---------------------------------
    print("\n[3] Quarterly coverage (10-Q/10-K) for core tags")
    core = ["Revenues", "CostOfRevenue", "GrossProfit", "OperatingIncomeLoss",
            "NetIncomeLoss", "Assets", "StockholdersEquity",
            "NetCashProvidedByUsedInOperatingActivities"]
    for tag in core:
        if tag not in gaap:
            print(f"  {tag}: MISSING")
            continue
        entries = quarterly_entries(gaap[tag])
        if not entries:
            print(f"  {tag}: no quarterly entries")
            continue
        first, last = entries[-1]["end"], entries[0]["end"]
        n = len(entries)
        print(f"  {tag:<50} {n:>3} quarters  {first} -> {last}")

    # --- 4. Revenues quarterly series (the anchor) --------------------------
    print("\n[4] Revenues quarterly series (most recent 16)")
    rev = quarterly_entries(gaap.get("Revenues", {}))
    for e in rev[:16]:
        print(f"  {e['end']}  {e['val']:>14,.0f}  {e['unit']:<8} form={e['form']}")

    print("\n[5] Missing tags (need manual mapping or drop):")
    if missing:
        for t in missing:
            print(f"  - {t}")
    else:
        print("  none — all planned tags resolved")

    return 0


if __name__ == "__main__":
    sys.exit(main())