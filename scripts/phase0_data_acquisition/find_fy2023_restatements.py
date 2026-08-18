"""Locate FY2023 quarters where the QUARTERLY value itself was restated in the API.

The restatement branch ("values differ, pick latest filed") is only exercised
if a quarterly (3-month duration) period has entries with differing vals across
filings. FY2023 annual and YTD restatements were confirmed earlier; now check
the pure quarterly values (Jul-Sep 2023, Oct-Dec 2023, etc.).
"""
import json
from collections import defaultdict
from pathlib import Path

data = json.loads(Path("data/raw/companyfacts_CIK0001404655.json").read_text(encoding="utf-8"))
gaap = data["facts"]["us-gaap"]

TAGS = ["GrossProfit", "NetIncomeLoss", "OperatingIncomeLoss", "CostOfRevenue",
        "GeneralAndAdministrativeExpense", "StockholdersEquity", "Assets", "Revenues",
        "RevenueFromContractWithCustomerExcludingAssessedTax"]

print("FY2023 periods with MULTIPLE filings and differing vals (per tag):")
print("-" * 100)
for tag in TAGS:
    td = gaap.get(tag)
    if not td:
        continue
    by_period = defaultdict(list)
    for unit, entries in td.get("units", {}).items():
        for e in entries:
            if e.get("fp") is not None and e.get("form") in ("10-Q", "10-K"):
                key = (e.get("start", e["end"]), e["end"])
                if key[1] and key[1].startswith("2023"):
                    by_period[key].append({**e, "unit": unit})
    for (s, e), entries in sorted(by_period.items()):
        distinct = sorted({x["val"] for x in entries})
        if len(distinct) > 1:
            detail = " | ".join(
                f"{x['val']:,} filed={x.get('filed')} form={x.get('form')}"
                for x in sorted(entries, key=lambda x: x.get("filed", ""))
            )
            print(f"  {tag:<48} {s} -> {e}")
            print(f"      {detail}")
