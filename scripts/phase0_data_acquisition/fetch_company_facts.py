"""Phase 0 / Phase 1 — Fetch SEC EDGAR Company Facts for HubSpot Inc. (CIK 1404655).

Downloads the full companyfacts JSON once and caches it locally so later
phases never re-hit the API. SEC requires a descriptive User-Agent; we send
one on every request and respect the 10 req/s rate limit by only ever making
a single request (the cache makes repeat runs free).

Usage:
    python scripts/phase0_data_acquisition/fetch_company_facts.py [--force]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import requests

CIK = "0001404655"
URL = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{CIK}.json"
USER_AGENT = "Driver-Based Rolling Forecast Engine research@example.com"

ROOT = Path(__file__).resolve().parents[2]
CACHE_PATH = ROOT / "data" / "raw" / f"companyfacts_CIK{CIK}.json"


def fetch(force: bool = False) -> dict:
    if CACHE_PATH.exists() and not force:
        print(f"[cache] using cached file: {CACHE_PATH}")
        return json.loads(CACHE_PATH.read_text(encoding="utf-8"))

    print(f"[fetch] GET {URL}")
    resp = requests.get(URL, headers={"User-Agent": USER_AGENT}, timeout=120)
    resp.raise_for_status()
    data = resp.json()

    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(data), encoding="utf-8")
    print(f"[save] wrote {CACHE_PATH} ({CACHE_PATH.stat().st_size / 1e6:.1f} MB)")
    time.sleep(0.1)  # be polite to EDGAR
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="re-download even if cached")
    args = parser.parse_args()

    data = fetch(force=args.force)

    entity = data.get("entityName", "?")
    cik = data.get("cik", "?")
    facts = data.get("facts", {})
    taxonomies = list(facts.keys())
    n_fact_groups = sum(len(v) for v in facts.values())

    print(f"\n=== Company Facts summary ===")
    print(f"entityName : {entity}")
    print(f"cik        : {cik}")
    print(f"taxonomies : {taxonomies}")
    print(f"fact groups: {n_fact_groups}")

    # Fiscal year end lives in the dei taxonomy
    dei = facts.get("dei", {})
    fye = dei.get("EntityCurrentReportingStatus", {})
    # Look for DocumentFiscalYearFocus / EntityFiscalYearEnd
    for tag in ("EntityFiscalYearEnd", "DocumentFiscalYearFocus", "EntityCurrentReportingStatus"):
        if tag in dei:
            units = dei[tag].get("units", {})
            for unit, entries in units.items():
                if entries:
                    print(f"dei:{tag} [{unit}] -> {entries[-1].get('val')} (as of {entries[-1].get('end')})")
    return 0


if __name__ == "__main__":
    sys.exit(main())