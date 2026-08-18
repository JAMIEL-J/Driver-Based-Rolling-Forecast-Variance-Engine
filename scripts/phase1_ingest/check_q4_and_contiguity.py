"""Check Q4 quarterly values exist for the revenue tag (10-K annual vs Q4 split)."""
import json
from pathlib import Path

data = json.loads(Path("data/raw/companyfacts_CIK0001404655.json").read_text(encoding="utf-8"))
td = data["facts"]["us-gaap"]["RevenueFromContractWithCustomerExcludingAssessedTax"]

print("Q4 quarterly entries (start=Oct 1):")
for unit, entries in td.get("units", {}).items():
    for e in entries:
        s = e.get("start", "")
        if s[5:] == "10-01" and e.get("form") in ("10-Q", "10-K"):
            print(f"  {e['end']}  {e['val']:>13,.0f}  form={e['form']}  filed={e.get('filed')}")

print("\nAll quarterly period-ends (10-Q/10-K, fp present):")
ends = sorted({e["end"] for unit, entries in td.get("units", {}).items()
               for e in entries if e.get("fp") is not None and e.get("form") in ("10-Q", "10-K")})
print(f"  {len(ends)} distinct quarter ends: {ends[0]} -> {ends[-1]}")
# check contiguity
from datetime import date
gap = False
for a, b in zip(ends, ends[1:]):
    ya, ma = int(a[:4]), int(a[5:7])
    yb, mb = int(b[:4]), int(b[5:7])
    expected = (ya + (1 if ma == 12 else 0), 3 if ma == 12 else ma + 3)
    if (yb, mb) != expected:
        print(f"  GAP between {a} and {b}")
        gap = True
print("  no gaps in quarterly series" if not gap else "  ^ gaps found above")
