"""Inspect the Q4 2025 8-K static file content."""
import html as html_mod
import re
import requests

HEADERS = {"User-Agent": "Driver-Based Rolling Forecast Engine research@example.com"}

url = "https://ir.hubspot.com/static-files/9a43d64a-6547-4a58-a687-c05ca460f087"
r = requests.get(url, headers=HEADERS, timeout=60)
print("status:", r.status_code, "len:", len(r.text), "ctype:", r.headers.get("content-type"))

raw = r.text
raw = re.sub(r"(?is)<script.*?</script>", " ", raw)
raw = re.sub(r"(?is)<style.*?</style>", " ", raw)
raw = re.sub(r"(?is)<br[^>]*>", "\n", raw)
raw = re.sub(r"(?is)</(p|tr|div|li|h1|h2|h3|h4)>", "\n", raw)
raw = re.sub(r"(?s)<[^>]+>", " ", raw)
raw = html_mod.unescape(raw)
raw = re.sub(r"[ \t\u00a0]+", " ", raw)
print("text len:", len(raw))
for pat in [r"Grew Customers to[^.]{0,100}", r"Average Subscription Revenue Per Customer[^.]{0,120}"]:
    for m in re.finditer(pat, raw, re.I):
        print(">>>", m.group(0).strip())