"""Dump the raw HTML rows for the two convertible notes balance sheet lines."""
import re

html = open(r"C:\Users\acer\AppData\Local\Temp\opencode\hubs-20220930.htm", encoding="utf-8").read()

for p in [362910, 394533]:
    s = max(0, p - 100)
    e = min(len(html), p + 1500)
    chunk = html[s:e]
    tags = re.findall(r'name="([^"]+)"', chunk)
    print("POS", p, "-> tags:", tags)
    print("===")