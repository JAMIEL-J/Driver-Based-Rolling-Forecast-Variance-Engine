import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
rows = list(csv.DictReader(open(ROOT / "data/processed/rolling_forecasts.csv", encoding="utf-8")))
print("total rows:", len(rows))
print("as_ofs:", sorted(set(r["as_of"] for r in rows)))
print("scenarios:", len(set(r["scenario"] for r in rows)))
print("metrics:", sorted(set(r["metric"] for r in rows)))
# one row per as_of/scenario/period/metric?
c = Counter((r["as_of"], r["scenario"], r["period_end"], r["metric"]) for r in rows)
dups = [k for k, v in c.items() if v > 1]
print("duplicate keys:", len(dups))
# sample: base forecast made 2024-12-31
print("\nBase forecast from 2024-12-31:")
for r in rows:
    if r["as_of"] == "2024-12-31" and r["scenario"] == "base" and r["metric"] == "revenue":
        print(f"  {r['period_end']}: {float(r['value']):,.0f}")