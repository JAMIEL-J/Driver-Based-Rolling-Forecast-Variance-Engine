"""Debug: extract text from the Q1 2022 PR and inspect 'customers' context."""
import html as html_mod
import re
import requests

HEADERS = {"User-Agent": "Driver-Based Rolling Forecast Engine research@example.com"}

url = "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q1-2022-results"
raw = requests.get(url, headers=HEADERS, timeout=60).text

raw = re.sub(r"(?is)<script.*?</script>", " ", raw)
raw = re.sub(r"(?is)<style.*?</style>", " ", raw)
raw = re.sub(r"(?is)<br[^>]*>", "\n", raw)
raw = re.sub(r"(?is)</(p|tr|div|li|h1|h2|h3|h4)>", "\n", raw)
raw = re.sub(r"(?s)<[^>]+>", " ", raw)
raw = html_mod.unescape(raw)
raw = re.sub(r"[ \t\u00a0]+", " ", raw)

print("text len:", len(raw))
for m in re.finditer(r"customers", raw, re.I):
    s = max(0, m.start() - 150)
    print(">>>", raw[s:m.end() + 150].replace("\n", " | "))
    print("---")