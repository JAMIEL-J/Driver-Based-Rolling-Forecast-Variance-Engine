"""Stream B: fetch HubSpot earnings releases 2019-Q1 .. 2026-Q2 and extract KPI rows.

Manual compilation (GEMINI.md constraint #2): KPIs come from earnings releases,
NOT from XBRL. Each extracted value below will be hand-verified before loading
into kpi_quarterly, and every row keeps its source URL.

Extracts from each release:
  - Total customers (end of period)
  - Average subscription revenue per customer (ASRPC)
  - Net new customers (narrative, when disclosed)
  - Net revenue retention / dollar retention mentions (when disclosed)

Output: data/raw/kpi_extract_raw.txt (audit trail of raw snippets).
"""

from __future__ import annotations

import html as html_mod
import re
from pathlib import Path

import requests

HEADERS = {
    "User-Agent": "Driver-Based Rolling Forecast Engine research@example.com",
}

# Quarter -> press release URL
URLS = {
    "2019-03-31": "https://www.hubspot.com/company-news/hubspot-reports-q1-2019-results",
    "2019-06-30": "https://www.sec.gov/Archives/edgar/data/1404655/000119312519214096/d786389dex991.htm",
    "2019-09-30": "https://www.hubspot.com/company-news/hubspot-reports-q3-2019-results",
    "2019-12-31": "https://www.hubspot.com/company-news/hubspot-reports-q4-and-full-year-2019-results",
    "2020-03-31": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q1-2020-results",
    "2020-06-30": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q2-2020-results",
    "2020-09-30": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q3-2020-results",
    "2020-12-31": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q4-and-full-year-2020-results",
    "2021-03-31": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q1-2021-results",
    "2021-06-30": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q2-2021-results",
    "2021-09-30": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q3-2021-results",
    "2021-12-31": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q4-and-full-year-2021-results",
    "2022-03-31": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q1-2022-results",
    "2022-06-30": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q2-2022-results",
    "2022-09-30": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q3-2022-results",
    "2022-12-31": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q4-and-full-year-2022-results",
    "2023-03-31": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q1-2023-results",
    "2023-06-30": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q2-2023-results",
    "2023-09-30": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q3-2023-results",
    "2023-12-31": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q4-and-full-year-2023-results",
    "2024-03-31": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q1-2024-results",
    "2024-06-30": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q2-2024-results",
    "2024-09-30": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q3-2024-results",
    "2024-12-31": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q4-and-full-year-2024-results",
    "2025-03-31": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q1-2025-results",
    "2025-06-30": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q2-2025-results",
    "2025-09-30": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q3-2025-results",
    "2025-12-31": "https://www.sec.gov/Archives/edgar/data/1404655/000119312526046563/hubs-ex99_1.htm",
    "2026-03-31": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-strong-q1-2026-results",
    "2026-06-30": "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q2-2026-results",
}


def fetch_text(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=60)
    r.raise_for_status()
    return r.text


def html_to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<script.*?</script>", " ", raw)
    raw = re.sub(r"(?is)<style.*?</style>", " ", raw)
    raw = re.sub(r"(?is)<br[^>]*>", "\n", raw)
    raw = re.sub(r"(?is)</(p|tr|div|li|h1|h2|h3|h4)>", "\n", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    raw = html_mod.unescape(raw)
    raw = re.sub(r"[ \t\u00a0]+", " ", raw)
    return raw


def extract_kpis(text: str, period: str) -> dict:
    out = {"period": period}
    # Total customers: narrative "Grew [total] customers to X at <date>" or table row
    m = re.search(r"Grew (?:total )?customers to\s*([\d,]+)", text, re.I)
    if not m:
        m = re.search(r"Total customers\s*\n?\s*([\d,]+)", text, re.I)
    if m:
        out["customers"] = int(m.group(1).replace(",", ""))
    # ASRPC: "Average Subscription Revenue Per Customer was $X" or table row
    m = re.search(r"Average Subscription Revenue Per Customer was\s*\$?\s*([\d,]+\.?\d*)", text, re.I)
    if not m:
        m = re.search(r"Average subscription revenue per customer\s*\n?\s*\$?\s*([\d,]+\.?\d*)", text, re.I)
    if m:
        out["asrpc"] = float(m.group(1).replace(",", ""))
    # Net new customers (narrative)
    m = re.search(r"(?:added|additions? of|net new customers? of|we added)\s*([\d,]+)\s*(?:net new)?\s*customers?", text, re.I)
    if m:
        out["net_new"] = int(m.group(1).replace(",", ""))
    # NRR / retention mentions
    for pat in [r"net revenue retention[^.]{0,120}", r"dollar[ -]based retention[^.]{0,120}",
                r"customer dollar retention[^.]{0,120}", r"gross revenue retention[^.]{0,120}",
                r"net revenue retention rate[^.]{0,120}"]:
        m = re.search(pat, text, re.I)
        if m:
            out.setdefault("retention_notes", []).append(m.group(0).strip())
    return out


def main() -> None:
    out_file = Path(__file__).resolve().parents[2] / "data" / "raw" / "kpi_extract_raw.txt"
    results = []
    with out_file.open("w", encoding="utf-8") as log:
        for period, url in URLS.items():
            log.write(f"\n{'=' * 70}\nPERIOD {period}\nURL {url}\n")
            try:
                text = html_to_text(fetch_text(url))
                k = extract_kpis(text, period)
                results.append(k)
                log.write(f"EXTRACT {k}\n")
                # audit snippet: 400 chars around 'customers'
                for m in re.finditer(r"customers", text, re.I):
                    s = max(0, m.start() - 60)
                    log.write(f"SNIP {text[s:m.end() + 80]}\n")
            except Exception as exc:  # noqa: BLE001
                log.write(f"ERROR {exc}\n")
                results.append({"period": period, "error": str(exc)})
    print(json_dump(results))


def json_dump(results) -> str:
    import json
    return json.dumps(results, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()