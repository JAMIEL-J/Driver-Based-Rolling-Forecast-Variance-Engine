"""Dump the full table row containing the convertible notes line."""
import re

html = open(r"C:\Users\acer\AppData\Local\Temp\opencode\hubs-20220930.htm", encoding="utf-8").read()

for p in [362910, 394533]:
    # find the enclosing <tr>...</tr>
    row_start = html.rfind("<tr", 0, p)
    row_end = html.find("</tr>", p)
    row = html[row_start:row_end + 5]
    # extract all ix:nonFraction tags and their names/values
    facts = re.findall(r'<ix:nonFraction[^>]*name="([^"]+)"[^>]*>([^<]*)</ix:nonFraction>', row)
    print("POS", p, "facts:", facts)
    print("===")