"""List files in the Q4 2025 8-K accession and fetch exhibit 99.1."""
import html as html_mod
import re
import requests

HEADERS = {"User-Agent": "Driver-Based Rolling Forecast Engine research@example.com"}

acc = "000119312526046563"
r = requests.get(f"https://www.sec.gov/Archives/edgar/data/1404655/{acc}/", headers=HEADERS, timeout=60)
for m in re.finditer(r'href="([^"]+)"', r.text):
    href = m.group(1)
    if "index" not in href and href.endswith((".htm", ".html")):
        print(href)