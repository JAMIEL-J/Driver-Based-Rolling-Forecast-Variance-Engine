"""Find how the Q3 2022 10-Q balance sheet tags the convertible notes."""
import re

html = open(r"C:\Users\acer\AppData\Local\Temp\opencode\hubs-20220930.htm", encoding="utf-8").read()

# The balance sheet line might be 'Convertible senior notes' with the tag on a
# nearby cell. Search for the label text and dump the surrounding raw HTML.
for m in re.finditer(r"Convertible senior notes", html):
    s = max(0, m.start() - 200)
    e = min(len(html), m.end() + 200)
    chunk = html[s:e]
    # only show rows that look like balance sheet lines (contain a value cell)
    if "nonFraction" in chunk or "nonNumeric" in chunk:
        print("RAW:", chunk[:600])
        print("===")