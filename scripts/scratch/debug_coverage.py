"""Debug: full coverage of CostOfRevenue and EarningsPerShareDiluted."""
import json
import sys
from pathlib import Path

sys.path.insert(0, "src")
from fpa.ingest import entries_for

data = json.loads(Path("data/raw/companyfacts_CIK0001404655.json").read_text(encoding="utf-8"))
gaap = data["facts"]["us-gaap"]

for tag in ["CostOfRevenue", "EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted",
            "InterestExpense", "InterestExpenseNonoperating", "InterestIncomeExpenseNet"]:
    td = gaap.get(tag)
    print(f"\n=== {tag} ===")
    if not td:
        print("  MISSING TAG")
        continue
    entries = [e for e in entries_for(td) if e.get("form") in ("10-Q", "10-K")]
    ends = sorted({e["end"] for e in entries})
    print(f"  {len(entries)} entries, {len(ends)} distinct ends: {ends[0] if ends else '-'} -> {ends[-1] if ends else '-'}")
    # show a sample of quarterly-ish entries (dur <= 95)
    from datetime import date
    for e in entries:
        s = e.get("start")
        if not s:
            continue
        dur = (date.fromisoformat(e["end"]) - date.fromisoformat(s)).days
        if dur <= 95 and e["end"] >= "2021-01-01":
            print(f"    end={e['end']} start={s} dur={dur} val={e['val']:,} fp={e.get('fp')} form={e.get('form')} filed={e.get('filed')}")
            break  # one sample per tag is enough