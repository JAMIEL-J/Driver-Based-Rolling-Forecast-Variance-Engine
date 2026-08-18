"""Find the XBRL tag on the 'Convertible senior notes' balance sheet line in Q3 2022 10-Q."""
import re

html = open(r"C:\Users\acer\AppData\Local\Temp\opencode\hubs-20220930.htm", encoding="utf-8").read()

for m in re.finditer(r"Convertible senior notes", html):
    s = max(0, m.start() - 300)
    e = min(len(html), m.end() + 300)
    chunk = html[s:e]
    if "ix:nonFraction" in chunk:
        tags = re.findall(r'name="([^"]+)"', chunk)
        vals = re.findall(r"ix:nonFraction[^>]*>([\d,]+)<", chunk)
        print("tags:", tags)
        print("vals:", vals)
        print("---")