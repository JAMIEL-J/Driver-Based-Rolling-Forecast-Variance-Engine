"""Verify ASRPC sentences for suspicious quarters directly from PR text."""
import html as html_mod
import re
import requests

HEADERS = {"User-Agent": "Driver-Based Rolling Forecast Engine research@example.com"}

URLS = {
    "2023-12-31": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q4-and-full-year-2023-results",
    "2023-03-31": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q1-2023-results",
    "2019-03-31": "https://www.hubspot.com/company-news/hubspot-reports-q1-2019-results",
}


def html_to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<script.*?</script>", " ", raw)
    raw = re.sub(r"(?is)<style.*?</style>", " ", raw)
    raw = re.sub(r"(?is)<br[^>]*>", "\n", raw)
    raw = re.sub(r"(?is)</(p|tr|div|li|h1|h2|h3|h4)>", "\n", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    raw = html_mod.unescape(raw)
    raw = re.sub(r"[ \t\u00a0]+", " ", raw)
    return raw


for period, url in URLS.items():
    print(f"=== {period} ===")
    text = html_to_text(requests.get(url, headers=HEADERS, timeout=60).text)
    for m in re.finditer(r"Average Subscri\w+ Revenue Per Customer[^.]{0,140}", text, re.I):
        print("  ASRPC:", m.group(0).strip())
    for m in re.finditer(r"Grew (?:total )?[Cc]ustomers to[^.]{0,140}", text):
        print("  CUST:", m.group(0).strip())
    print()