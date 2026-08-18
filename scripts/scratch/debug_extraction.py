"""Debug: why do cash flow tags only extract Q1 values?"""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, "src")
from fpa.ingest import entries_for

data = json.loads(Path("data/raw/companyfacts_CIK0001404655.json").read_text(encoding="utf-8"))
gaap = data["facts"]["us-gaap"]

for tag in ["NetCashProvidedByUsedInOperatingActivities", "CostOfRevenue", "EarningsPerShareDiluted"]:
    td = gaap.get(tag)
    print(f"\n=== {tag} ===")
    if not td:
        print("  MISSING TAG")
        continue
    for e in entries_for(td):
        if e.get("end") in ("2019-03-31", "2019-06-30", "2019-09-30", "2019-12-31") and e.get("form") in ("10-Q", "10-K"):
            s = e.get("start")
            dur = None
            if s:
                dur = (date.fromisoformat(e["end"]) - date.fromisoformat(s)).days
            print(f"  end={e['end']} start={s} dur={dur} val={e['val']:,} fp={e.get('fp')} form={e.get('form')} filed={e.get('filed')}")