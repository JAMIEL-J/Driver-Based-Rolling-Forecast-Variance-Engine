"""Find the cash flow statement in the Q3 2022 10-Q and extract YTD operating cash flow."""
import re

html = open(r"C:\Users\acer\AppData\Local\Temp\opencode\hubs-20220930.htm", encoding="utf-8").read()

# The cash flow statement header
for pat in ["Cash Flows from Operating Activities", "Operating Activities"]:
    idx = html.find(pat)
    print(pat, "->", idx)

# Find all NetCashProvidedByUsedInOperatingActivities facts anywhere in the doc
for m in re.finditer(r'name="us-gaap:NetCashProvidedByUsedInOperatingActivities"', html):
    s = max(0, m.start() - 200)
    e = min(len(html), m.end() + 300)
    chunk = html[s:e]
    # context ref
    ctx = re.findall(r'contextRef="([^"]+)"', chunk)
    val = re.findall(r'>([\d,()]+)<', chunk)
    print("ctx:", ctx, "val:", val)
    print("---")