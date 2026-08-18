"""Map all operating cash flow facts in the Q3 2022 10-Q to their contexts/periods."""
import re

html = open(r"C:\Users\acer\AppData\Local\Temp\opencode\hubs-20220930.htm", encoding="utf-8").read()

# 1. Extract all contexts with their period info
ctx_periods = {}
for m in re.finditer(r'<xbrli:context id="([^"]+)">(.*?)</xbrli:context>', html, re.S):
    cid, body = m.group(1), m.group(2)
    start = re.search(r"<xbrli:startDate>([^<]+)</xbrli:startDate>", body)
    end = re.search(r"<xbrli:endDate>([^<]+)</xbrli:endDate>", body)
    inst = re.search(r"<xbrli:instant>([^<]+)</xbrli:instant>", body)
    if start and end:
        ctx_periods[cid] = (start.group(1), end.group(1))
    elif inst:
        ctx_periods[cid] = ("instant", inst.group(1))

# 2. Find all operating cash flow facts
for m in re.finditer(r'<ix:nonFraction[^>]*name="us-gaap:NetCashProvidedByUsedInOperatingActivities"[^>]*>', html):
    tag = m.group(0)
    ctx = re.search(r'contextRef="([^"]+)"', tag)
    val_m = re.search(r'>([\d,()]+)<', html[m.end():m.end() + 200])
    if ctx and val_m:
        cid = ctx.group(1)
        print(f"ctx {cid} period={ctx_periods.get(cid)} value={val_m.group(1)}")