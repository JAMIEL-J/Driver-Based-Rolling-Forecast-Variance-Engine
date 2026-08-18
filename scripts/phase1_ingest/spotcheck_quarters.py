"""Phase 1 validation — 4-quarter spot-check against primary-source ground truth.

Every expected value below comes from a PRIMARY source (earnings press release
or the restating 10-Q on EDGAR), never from the Company Facts API or another
derived source. The 4th quarter (2023-Q3) is inside the FY2023 restatement
window and its expected values are the CORRECTED post-restatement numbers —
this is the check that exercises the "values differ, pick latest filed" branch
of the dedupe rule.

Ground truth sources:
  1. 2019-Q1  PR: https://www.hubspot.com/company-news/hubspot-reports-q1-2019-results (May 7, 2019)
  2. 2022-Q3  PR: https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q3-2022-results (Nov 2, 2022)
  3. 2023-Q3  RESTATED — Q3 2024 PR comparatives (Nov 6, 2024) + restating 10-Q
     (filed 2024-11-06, accession 0000950170-24-122373): GP 470,031+1,886=471,917;
     OI (20,442)+1,886=(18,556); NI (5,463)+1,886=(3,577); equity 1,199,384
     ("Balances at September 30, 2023" in restated equity statement)
  4. 2026-Q2  PR: https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q2-2026-results/ (Aug 5, 2026)

All values in thousands of USD.
"""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE_PATH = ROOT / "data" / "raw" / "companyfacts_CIK0001404655.json"

GROUND_TRUTH = {
    "2019-03-31": {
        "Revenue": 151_798, "GrossProfit": 122_220, "NetIncomeLoss": -11_100,
        "Assets": 1_370_125, "StockholdersEquity": 599_003,
        "source": "Q1 2019 press release (May 7, 2019)",
    },
    "2022-09-30": {
        "Revenue": 443_958, "GrossProfit": 361_831, "NetIncomeLoss": -31_411,
        "Assets": 2_296_919, "StockholdersEquity": 906_697,
        "source": "Q3 2022 press release (Nov 2, 2022)",
    },
    "2023-09-30": {
        "Revenue": 557_557, "GrossProfit": 471_917, "NetIncomeLoss": -3_577,
        "OperatingIncomeLoss": -18_556, "StockholdersEquity": 1_199_384,
        "source": "RESTATED — Q3 2024 PR comparatives + restating 10-Q filed 2024-11-06",
    },
    "2026-06-30": {
        "Revenue": 911_740, "GrossProfit": 750_861, "NetIncomeLoss": 43_338,
        "Assets": 3_504_395, "StockholdersEquity": 1_656_728,
        "source": "Q2 2026 press release (Aug 5, 2026)",
    },
}

# Display name -> actual us-gaap tag in the API response
TAG_MAP = {
    "Revenue": "RevenueFromContractWithCustomerExcludingAssessedTax",
    "GrossProfit": "GrossProfit",
    "NetIncomeLoss": "NetIncomeLoss",
    "OperatingIncomeLoss": "OperatingIncomeLoss",
    "Assets": "Assets",
    "StockholdersEquity": "StockholdersEquity",
}


def load() -> dict:
    return json.loads(CACHE_PATH.read_text(encoding="utf-8"))


def extract_quarterly(gaap: dict, tag: str, end: str):
    """Flow-tag extraction: shortest duration ending at `end`; most recent filing wins.

    Returns (val, filed, form) or None.
    """
    td = gaap.get(tag)
    if not td:
        return None
    candidates = []
    for unit, entries in td.get("units", {}).items():
        for e in entries:
            if e.get("end") != end or not e.get("start"):
                continue
            if e.get("start") == e.get("end"):
                continue
            start_d = date.fromisoformat(e["start"])
            end_d = date.fromisoformat(e["end"])
            dur = (end_d - start_d).days
            if 80 <= dur <= 95:  # quarterly window
                candidates.append(e)
    if not candidates:
        return None
    best = max(candidates, key=lambda e: (e.get("filed") or ""))
    return best["val"], best.get("filed"), best.get("form")


def extract_point_in_time(gaap: dict, tag: str, end: str):
    """Balance-sheet extraction: entry with end == period end; most recent filing wins."""
    td = gaap.get(tag)
    if not td:
        return None
    candidates = []
    for unit, entries in td.get("units", {}).items():
        for e in entries:
            if e.get("end") == end and not e.get("start"):
                candidates.append(e)
    if not candidates:
        return None
    best = max(candidates, key=lambda e: (e.get("filed") or ""))
    return best["val"], best.get("filed"), best.get("form")


def main() -> int:
    data = load()
    gaap = data["facts"]["us-gaap"]
    failures = 0
    checks = 0

    print("=" * 100)
    print("SPOT-CHECK: 4 quarters x 5 tags vs primary-source ground truth")
    print("=" * 100)
    for end, expected in GROUND_TRUTH.items():
        print(f"\n--- {end}  [{expected['source']}]")
        for tag, exp_val in expected.items():
            if tag == "source":
                continue
            if tag in ("Assets", "StockholdersEquity"):
                r = extract_point_in_time(gaap, TAG_MAP[tag], end)
            else:
                r = extract_quarterly(gaap, TAG_MAP[tag], end)
            checks += 1
            if r is None:
                print(f"  [FAIL] {tag:<28} MISSING in API")
                failures += 1
                continue
            val, filed, form = r
            ok = val == exp_val * 1000
            if not ok:
                failures += 1
            print(f"  [{'PASS' if ok else 'FAIL'}] {tag:<28} API={val/1000:>12,.0f}K  "
                  f"expected={exp_val:>12,.0f}K  (filed {filed}, {form})")

    print("\n" + "=" * 100)
    if failures:
        print(f"RESULT: {failures}/{checks} checks FAILED — investigate before Phase 2.")
        return 1
    print(f"RESULT: all {checks} checks PASSED — ingestion logic reproduces primary sources, "
          "including the FY2023 restatement branch.")
    return 0


if __name__ == "__main__":
    sys.exit(main())