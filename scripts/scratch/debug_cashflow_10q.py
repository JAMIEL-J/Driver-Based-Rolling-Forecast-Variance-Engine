"""Verify YTD operating cash flow figures in the Q3 2022 10-Q against our derived quarterly values."""
import re

html = open(r"C:\Users\acer\AppData\Local\Temp\opencode\hubs-20220930.htm", encoding="utf-8").read()

# Find the cash flow statement rows: Net cash provided by operating activities
for m in re.finditer(r"Net cash provided by operating activities", html):
    s = max(0, m.start() - 100)
    e = min(len(html), m.end() + 1200)
    chunk = html[s:e]
    facts = re.findall(r'<ix:nonFraction[^>]*name="([^"]+)"[^>]*>([^<]*)</ix:nonFraction>', chunk)
    if facts:
        print("row facts:", facts)
        print("===")