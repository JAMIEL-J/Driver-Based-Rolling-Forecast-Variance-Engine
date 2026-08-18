"""Phase 0 follow-up — quantify restatements and unit variance in the real payload.

Two checks the reviewer flagged:
1. Dedupe rule must key on (start, end) and resolve differing vals by most-recent
   filing (restatement handling), not (start, end, val) which silently keeps
   conflicting numbers.
2. Unit consistency: every value pulled for a tag must use the same unit across
   the whole series (USD, USD/shares, shares...). A scale change between filings
   would silently corrupt ratios.

This script reports, per planned tag:
  - how many (start, end) periods have MULTIPLE distinct vals across filings
    (i.e., restatements exist and the rule matters)
  - the set of units seen across all quarterly entries
"""
import json
from collections import defaultdict
from pathlib import Path

data = json.loads(Path("data/raw/companyfacts_CIK0001404655.json").read_text(encoding="utf-8"))
gaap = data["facts"]["us-gaap"]

TAGS = [
    "RevenueFromContractWithCustomerExcludingAssessedTax", "CostOfRevenue", "GrossProfit",
    "ResearchAndDevelopmentExpense", "SellingAndMarketingExpense", "GeneralAndAdministrativeExpense",
    "OperatingIncomeLoss", "InterestExpense", "InvestmentIncomeInterest", "NetIncomeLoss",
    "EarningsPerShareDiluted", "CashAndCashEquivalentsAtCarryingValue",
    "AvailableForSaleSecuritiesDebtSecuritiesCurrent", "AccountsReceivableNetCurrent", "Assets",
    "AccountsPayableCurrent", "ContractWithCustomerLiabilityCurrent",
    "ConvertibleLongTermNotesPayable", "ConvertibleNotesPayableCurrent", "StockholdersEquity",
    "Liabilities", "NetCashProvidedByUsedInOperatingActivities",
    "NetCashProvidedByUsedInInvestingActivities", "NetCashProvidedByUsedInFinancingActivities",
    "DepreciationDepletionAndAmortization", "ShareBasedCompensation",
]


def quarterly_entries(tag_data):
    out = []
    for unit, entries in tag_data.get("units", {}).items():
        for e in entries:
            if e.get("fp") is not None and e.get("form") in ("10-Q", "10-K"):
                out.append({**e, "unit": unit})
    return out


print(f"{'tag':<58} {'periods':>7} {'restated':>9} {'units':>22}")
print("-" * 100)
for tag in TAGS:
    td = gaap.get(tag)
    if not td:
        print(f"{tag:<58} MISSING")
        continue
    entries = quarterly_entries(td)
    if not entries:
        print(f"{tag:<58} no quarterly entries")
        continue
    by_period = defaultdict(list)
    units = set()
    for e in entries:
        # point-in-time (balance sheet) entries have no start; key on end only
        key = (e.get("start", e["end"]), e["end"])
        by_period[key].append(e)
        units.add(e["unit"])
    restated = sum(1 for k, v in by_period.items() if len({e["val"] for e in v}) > 1)
    print(f"{tag:<58} {len(by_period):>7} {restated:>9} {str(sorted(units))[:22]:>22}")

print()
print("=== Example restatements (same period, differing vals) ===")
for tag in ["GrossProfit", "NetIncomeLoss", "OperatingIncomeLoss", "RevenueFromContractWithCustomerExcludingAssessedTax"]:
    td = gaap.get(tag)
    if not td:
        continue
    by_period = defaultdict(list)
    for e in quarterly_entries(td):
        key = (e.get("start", e["end"]), e["end"])
        by_period[key].append(e)
    shown = 0
    for (s, e), entries in sorted(by_period.items(), key=lambda kv: kv[0][1], reverse=True):
        distinct = {x["val"] for x in entries}
        if len(distinct) > 1:
            rows = sorted(entries, key=lambda x: x.get("filed", ""))
            detail = " | ".join(f"{x['val']:,} (filed {x.get('filed')})" for x in rows)
            print(f"  {tag}: {s} -> {e}: {detail}")
            shown += 1
            if shown >= 2:
                break