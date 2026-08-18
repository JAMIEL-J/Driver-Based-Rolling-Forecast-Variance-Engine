"""Dump the balance sheet section of the Q3 2022 10-Q to find the debt tag."""
import re

html = open(r"C:\Users\acer\AppData\Local\Temp\opencode\hubs-20220930.htm", encoding="utf-8").read()

# Find the balance sheet: look for 'Consolidated Balance Sheets'
idx = html.find("Consolidated Balance Sheets")
print("balance sheet at:", idx)
if idx == -1:
    idx = html.find("Balance Sheets")
    print("alt at:", idx)

# Find 'Convertible senior notes' occurrences and their positions
positions = [m.start() for m in re.finditer(r"Convertible senior notes", html)]
print("occurrences:", len(positions), positions[:10])

# Check what's around the first few — are they in the balance sheet table?
for p in positions[:5]:
    s = max(0, p - 100)
    e = min(len(html), p + 100)
    print(f"--- pos {p}:", html[s:e].replace("\n", " ")[:200])