"""Fetch HubSpot quarterly earnings PRs (8-K ex-99.1 exhibits) from EDGAR.

PRs contain the exact subscription / services revenue split (not in XBRL for
2019+; SubscriptionRevenue tag ends 2018) plus next-quarter guidance (used in
later phases as an external benchmark).

Selection: for each quarter end, consider all 8-Ks filed in the following
~80 days; pick the one whose ex-99.1 exhibit (or primary document) contains
earnings language ("revenue" + "million"/"billion" + "quarter"). Non-earnings
8-Ks (board changes, stock plans, M&A) are rejected by the content check.

Output:
  data/raw/prs/<period_end>.htm   — PR HTML per quarter
  data/raw/pr_manifest.json       — URL + filing date per quarter
"""
import json
import os
import re
import sys
import time
import requests

UA = {"User-Agent": "Driver-Based Rolling Forecast Engine research@example.com"}
OUT_DIR = "data/raw/prs"
os.makedirs(OUT_DIR, exist_ok=True)

CIK = "1404655"
SUBMISSIONS = f"https://data.sec.gov/submissions/CIK{int(CIK):010d}.json"
DELAY = 1.2  # seconds between EDGAR requests (fair-access policy)


def get(url, retries=4):
    for i in range(retries):
        try:
            r = requests.get(url, headers=UA, timeout=60)
            r.raise_for_status()
            return r
        except requests.exceptions.RequestException as e:
            if i == retries - 1:
                raise
            time.sleep(2 ** (i + 1))
    raise RuntimeError("unreachable")


def is_earnings_pr(text):
    """Earnings PRs always state revenue in millions/billions for the quarter."""
    t = re.sub(r"<[^>]+>", " ", text)
    t = re.sub(r"\s+", " ", t)
    return bool(
        re.search(r"revenue", t, re.I)
        and re.search(r"(million|billion)", t, re.I)
        and re.search(r"\bquarter\b", t, re.I)
    )


def main():
    sub = get(SUBMISSIONS).json()
    recent = sub.get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    dates = recent.get("filingDate", [])
    accs = recent.get("accessionNumber", [])
    docs = recent.get("primaryDocument", [])

    # All 8-Ks with filing date
    k8s = [
        (date, acc, doc)
        for form, date, acc, doc in zip(forms, dates, accs, docs)
        if form == "8-K"
    ]

    # Quarter ends 2018-Q1 .. 2026-Q2
    quarter_ends = []
    for y in range(2018, 2027):
        for m, d in ((3, 31), (6, 30), (9, 30), (12, 31)):
            quarter_ends.append(f"{y:04d}-{m:02d}-{d:02d}")
    quarter_ends = [q for q in quarter_ends if q <= "2026-06-30"]

    results = {}
    for period_end in quarter_ends:
        out = os.path.join(OUT_DIR, f"{period_end}.htm")

        # candidates: 8-Ks filed within 80 days after quarter end
        from datetime import datetime, timedelta
        pe_dt = datetime.strptime(period_end, "%Y-%m-%d")
        lo = pe_dt.strftime("%Y%m%d")
        hi = (pe_dt + timedelta(days=80)).strftime("%Y%m%d")
        cands = [k for k in k8s if lo < k[0].replace("-", "") <= hi]
        cands.sort(key=lambda k: k[0])  # earliest filing first

        found = None
        for date, acc, doc in cands:
            acc_no_dash = acc.replace("-", "")
            idx = get(
                f"https://www.sec.gov/Archives/edgar/data/{CIK}/{acc_no_dash}/index.json"
            ).json()
            time.sleep(DELAY)
            exhibit = None
            for item in idx.get("directory", {}).get("item", []):
                name = item.get("name", "")
                typ = item.get("type", "")
                if typ in ("EX-99.1", "EX-99") or re.search(r"ex-?99", name, re.I):
                    exhibit = name
                    break
            pr_doc = exhibit or doc  # some earnings 8-Ks have the PR as primary doc
            url = f"https://www.sec.gov/Archives/edgar/data/{CIK}/{acc_no_dash}/{pr_doc}"

            # reuse cached file if it already passes the earnings check
            if os.path.exists(out) and os.path.getsize(out) > 50_000:
                with open(out, encoding="utf-8", errors="replace") as fh:
                    cached_text = fh.read()
                if is_earnings_pr(cached_text):
                    found = (url, date, pr_doc, None)  # None = keep cached bytes
                    break

            html = get(url).text
            time.sleep(DELAY)
            if is_earnings_pr(html):
                found = (url, date, pr_doc, html)
                break
            print(f"    {period_end}: rejected {acc} ({pr_doc}) — not earnings PR")

        if found is None:
            print(f"  {period_end}: NO earnings PR found among {len(cands)} 8-Ks")
            continue
        url, date, pr_doc, html = found
        if html is not None:
            with open(out, "w", encoding="utf-8") as f:
                f.write(html)
            print(f"  {period_end}: {pr_doc} ({len(html)} bytes) from {date}")
        else:
            print(f"  {period_end}: cached ({os.path.getsize(out)} bytes)")
        results[period_end] = (url, date)

    with open("data/raw/pr_manifest.json", "w", encoding="utf-8") as f:
        json.dump({k: {"url": v[0], "filed": v[1]} for k, v in sorted(results.items())},
                  f, indent=2)
    print(f"\nSaved {len(results)} PRs to {OUT_DIR}/")


if __name__ == "__main__":
    sys.exit(main())