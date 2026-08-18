"""Fetch the Q4 2025 PR exhibit 99.1 and extract KPIs."""
import html as html_mod
import re
import requests

HEADERS = {"User-Agent": "Driver-Based Rolling Forecast Engine research@example.com"}

url = "https://www.sec.gov/Archives/edgar/data/1404655/000119312526046563/hubs-ex99_1.htm"
raw = requests.get(url, headers=HEADERS, timeout=60).text
raw = re.sub(r"(?is)<script.*?</script>", " ", raw)
raw = re.sub(r"(?is)<style.*?</style>", " ", raw)
raw = re.sub(r"(?is)<br[^>]*>", "\n", raw)
raw = re.sub(r"(?is)</(p|tr|div|li|h1|h2|h3|h4)>", "\n", raw)
raw = re.sub(r"(?s)<[^>]+>", " ", raw)
raw = html_mod.unescape(raw)
raw = re.sub(r"[ \t\u00a0]+", " ", raw)
for pat in [r"Grew Customers to[^.]{0,100}", r"Average Subscription Revenue Per Customer[^.]{0,120}",
            r"Total revenue was[^.]{0,80}", r"Calculated billings were[^.]{0,100}"]:
    for m in re.finditer(pat, raw, re.I):
        print(">>>", m.group(0).strip())