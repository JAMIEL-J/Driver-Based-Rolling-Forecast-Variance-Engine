"""Inspect all durations tagged for Dec-31 period ends on the revenue tag."""
import json
from pathlib import Path

data = json.loads(Path("data/raw/companyfacts_CIK0001404655.json").read_text(encoding="utf-8"))
td = data["facts"]["us-gaap"]["RevenueFromContractWithCustomerExcludingAssessedTax"]

for unit, entries in td.get("units", {}).items():
    for e in entries:
        if e.get("end") == "2021-12-31" or e.get("end") == "2022-12-31" or e.get("end") == "2023-12-31":
            print(f"  end={e['end']} start={e.get('start')} dur={e.get('dur')} val={e.get('val'):>13,.0f} "
                  f"form={e.get('form')} fp={e.get('fp')} filed={e.get('filed')}")
print()
# Any 3-month entries for Dec-31 ends across ALL years?
print("3-month (dur P3M) entries ending 12-31, any year:")
for unit, entries in td.get("units", {}).items():
    for e in entries:
        if e.get("end", "")[5:] == "12-31" and e.get("dur") == "P3M":
            print(f"  end={e['end']} start={e.get('start')} val={e['val']:>13,.0f} form={e.get('form')} filed={e.get('filed')}")
