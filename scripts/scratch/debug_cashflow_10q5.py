"""Resolve the two operating cash flow contexts in the Q3 2022 10-Q."""
import re

html = open(r"C:\Users\acer\AppData\Local\Temp\opencode\hubs-20220930.htm", encoding="utf-8").read()

for cid in ["C_f673c639-b3e8-4aab-ac1a-8b4e3683a29f", "C_2cb01589-f90d-462b-a764-21b9738ac065"]:
    m = re.search(r'<xbrli:context id="' + re.escape(cid) + r'">(.*?)</xbrli:context>', html, re.S)
    if m:
        body = m.group(1)
        start = re.search(r"<xbrli:startDate>([^<]+)</xbrli:startDate>", body)
        end = re.search(r"<xbrli:endDate>([^<]+)</xbrli:endDate>", body)
        inst = re.search(r"<xbrli:instant>([^<]+)</xbrli:instant>", body)
        print(cid, "start:", start.group(1) if start else None, "end:", end.group(1) if end else None,
              "instant:", inst.group(1) if inst else None)
    else:
        print(cid, "NOT FOUND")