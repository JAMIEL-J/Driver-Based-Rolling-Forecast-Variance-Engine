"""Repair pr_manifest.json URLs for quarters whose manifest entry points at a
non-earnings 8-K (board changes, stock plans, M&A) instead of the earnings PR.

The cached PR files on disk are correct (content-verified); only the URL
provenance entries are wrong for the 9 "special" quarters where the earliest
8-K in the window is not the earnings 8-K. Re-resolves each by content check.
"""
import json
import os
import re
import sys
import time
import requests

UA = {"User-Agent": "Driver-Based Rolling Forecast Engine research@example.com"}
CIK = "1404655"
SUBMISSIONS = f"https://data.sec.gov/submissions/CIK{int(CIK):010d}.json"
DELAY = 1.2


def get(url, retries=4):
    for i in range(retries):
        try:
            r = requests.get(url, headers=UA, timeout=60)
            r.raise_for_status()
            return r
        except requests.exceptions.RequestException:
            if i == retries - 1:
                raise
            time.sleep(2 ** (i + 1))


def is_earnings_pr(text):
    t = re.sub(r"<[^>]+>", " ", text)
    t = re.sub(r"\s+", " ", t)
    return bool(
        re.search(r"revenue", t, re.I)
        and re.search(r"(million|billion)", t, re.I)
        and re.search(r"\bquarter\b", t, re.I)
    )


def resolve(period_end, k8s):
    from datetime import datetime, timedelta
    pe_dt = datetime.strptime(period_end, "%Y-%m-%d")
    lo = pe_dt.strftime("%Y%m%d")
    hi = (pe_dt + timedelta(days=80)).strftime("%Y%m%d")
    cands = [k for k in k8s if lo < k[0].replace("-", "") <= hi]
    cands.sort(key=lambda k: k[0])
    for date, acc, doc in cands:
        acc_no_dash = acc.replace("-", "")
        idx = get(
            f"https://www.sec.gov/Archives/edgar/data/{CIK}/{acc_no_dash}/index.json"
        ).json()
        time.sleep(DELAY)
        exhibit = None
        for item in idx.get("directory", {}).get("item", []):
            name, typ = item.get("name", ""), item.get("type", "")
            if typ in ("EX-99.1", "EX-99") or re.search(r"ex-?99", name, re.I):
                exhibit = name
                break
        pr_doc = exhibit or doc
        url = f"https://www.sec.gov/Archives/edgar/data/{CIK}/{acc_no_dash}/{pr_doc}"
        html = get(url).text
        time.sleep(DELAY)
        if is_earnings_pr(html):
            return url, date
        print(f"    {period_end}: rejected {acc} ({pr_doc})")
    return None, None


def main():
    sub = get(SUBMISSIONS).json()
    recent = sub["filings"]["recent"]
    k8s = [
        (d, a, p)
        for f, d, a, p in zip(recent["form"], recent["filingDate"],
                              recent["accessionNumber"], recent["primaryDocument"])
        if f == "8-K"
    ]
    mpath = "data/raw/pr_manifest.json"
    m = json.load(open(mpath, encoding="utf-8"))
    fixed = 0
    for period_end in sorted(m):
        # keep entries whose URL document passes the earnings check
        url, filed = m[period_end]["url"], m[period_end]["filed"]
        try:
            r = get(url, retries=1)
            if r.ok and is_earnings_pr(r.text):
                continue
        except requests.exceptions.RequestException:
            pass
        print(f"repairing {period_end} (was {url.split('/')[-1]}, filed {filed})")
        new_url, new_filed = resolve(period_end, k8s)
        if new_url is None:
            print(f"  !! could not resolve {period_end}")
            continue
        m[period_end] = {"url": new_url, "filed": new_filed}
        print(f"  -> {new_url.split('/')[-1]} filed {new_filed}")
        fixed += 1
    json.dump(m, open(mpath, "w", encoding="utf-8"), indent=2)
    print(f"\nRepaired {fixed} manifest entries")


if __name__ == "__main__":
    sys.exit(main())