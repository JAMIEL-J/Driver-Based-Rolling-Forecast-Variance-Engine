"""Dump raw snippets around operating cash flow facts in the Q3 2022 10-Q."""
import re

html = open(r"C:\Users\acer\AppData\Local\Temp\opencode\hubs-20220930.htm", encoding="utf-8").read()

# Find all occurrences of the tag name anywhere
positions = [m.start() for m in re.finditer(r"NetCashProvidedByUsedInOperatingActivities", html)]
print("occurrences:", len(positions))
for p in positions:
    s = max(0, p - 300)
    e = min(len(html), p + 400)
    print(">>>", html[s:e].replace("\n", " ")[:700])
    print("===")