"""Find the Q4 2025 8-K exhibit 99.1 on SEC EDGAR and extract KPIs."""
import html as html_mod
import re
import requests

HEADERS = {"User-Agent": "Driver-Based Rolling Forecast Engine research@example.com"}

# submissions: find 8-K filed 2026-02-11
r = requests.get("https://data.sec.gov/submissions/CIK0001404655.json", headers=HEADERS, timeout=60)
d = r.json()
rec = d["filings"]["recent"]
for i, f in enumerate(rec["form"]):
    if f == "8-K" and rec["filingDate"][i] == "2026-02-11":
        acc = rec["accessionNumber"][i].replace("-", "")
        doc = rec["primaryDocument"][i]
        print("accession:", acc, "doc:", doc)
        url = f"https://www.sec.gov/Archives/edgar/data/1404655/{acc}/{doc}"
        print("url:", url)
        rr = requests.get(url, headers=HEADERS, timeout=60)
        raw = rr.text
        raw = re.sub(r"(?is)<script.*?</script>", " ", raw)
        raw = re.sub(r"(?is)<style.*?</style>", " ", raw)
        raw = re.sub(r"(?is)<br[^>]*>", "\n", raw)
        raw = re.sub(r"(?is)</(p|tr|div|li|h1|h2|h3|h4)>", "\n", raw)
        raw = re.sub(r"(?s)<[^>]+>", " ", raw)
        raw = html_mod.unescape(raw)
        raw = re.sub(r"[ \t\u00a0]+", " ", raw)
        for pat in [r"Grew Customers to[^.]{0,100}", r"Average Subscription Revenue Per Customer[^.]{0,120}"]:
            for m in re.finditer(pat, raw, re.I):
                print(">>>", m.group(0).strip())
        break