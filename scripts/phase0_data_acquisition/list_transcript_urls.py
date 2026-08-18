"""Enumerate all earnings-call transcript links from HubSpot's IR quarterly-results page."""
import re
import requests

UA = {"User-Agent": "Driver-Based Rolling Forecast Engine research@example.com"}
url = "https://ir.hubspot.com/financials/quarterly-results"
r = requests.get(url, headers=UA, timeout=60)
print("status", r.status_code, "len", len(r.text))

# The page groups quarters; capture the section header (year/quarter) preceding each link
# Simple approach: find all anchors with href=/static-files/... and their link text
links = re.findall(r'<a[^>]+href="(/static-files/[0-9a-f-]+)"[^>]*>(.*?)</a>', r.text, flags=re.S)
seen = set()
for href, label in links:
    if href in seen:
        continue
    seen.add(href)
    label = re.sub(r"<[^>]+>", "", label).strip()
    print(f"{href}  |  {label[:70]}")