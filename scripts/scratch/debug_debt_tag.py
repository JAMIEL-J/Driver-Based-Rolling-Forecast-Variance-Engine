"""Find the XBRL tag used for 'Convertible senior notes' in the Q3 2022 10-Q."""
import re
import requests

url = "https://www.sec.gov/Archives/edgar/data/1404655/000095017022021289/hubs-20220930.htm"
r = requests.get(url, headers={"User-Agent": "Driver-Based Rolling Forecast Engine research@example.com"}, timeout=120)
r.raise_for_status()
html = r.text

seen = set()
for m in re.finditer(r"Convertible senior notes", html):
    s = max(0, m.start() - 500)
    e = min(len(html), m.end() + 500)
    chunk = html[s:e]
    tags = re.findall(r'name="([^"]+)"', chunk)
    for t in tags:
        if t not in seen:
            seen.add(t)
            print(t)
print("---")
print("unique tags near 'Convertible senior notes':", len(seen))