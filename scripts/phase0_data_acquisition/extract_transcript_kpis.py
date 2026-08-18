"""Extract retention / NRR / ASRPC / customer KPIs from HubSpot earnings-call
transcripts hosted on the official IR site (ir.hubspot.com/static-files/...).

These transcripts are the citable public source for metrics NOT in press
releases: customer dollar retention (band), net revenue retention (NRR),
and sometimes net-new-customer / ASRPC commentary.

Outputs:
  data/raw/transcripts/<period>.txt      — full extracted text (PDF or HTML)
  data/raw/transcript_kpi_extract.txt    — matched sentences + source URLs
"""
import os
import re
import sys
import requests

UA = {"User-Agent": "Driver-Based Rolling Forecast Engine research@example.com"}
RAW_DIR = "data/raw/transcripts"
OUT_LOG = "data/raw/transcript_kpi_extract.txt"

# period -> (url, label)
TRANSCRIPTS = [
    ("2023-09-30", "https://ir.hubspot.com/static-files/9385a72c-624f-4277-913d-5002d1733ef5", "Q3 2023 call"),
    ("2023-12-31", "https://ir.hubspot.com/static-files/2bccaa7b-ee66-4b76-adbe-28b357425468", "Q4 2023 call"),
    ("2024-03-31", "https://ir.hubspot.com/static-files/6cba43da-fe56-4ed3-8e8e-1227d810e4c9", "Q1 2024 call"),
    ("2024-06-30", "https://ir.hubspot.com/static-files/38810961-f5ad-41ec-85ad-089bdd9379e9", "Q2 2024 call"),
    ("2024-09-30", "https://ir.hubspot.com/static-files/24c4ffc8-3a8f-4b6e-b15c-10363ea9b0a5", "Q3 2024 call"),
    ("2024-12-31", "https://ir.hubspot.com/static-files/69db7b03-79a2-4a05-88ff-3c085107a3be", "Q4 2024 call"),
    ("2025-03-31", "https://ir.hubspot.com/static-files/09358d7f-7b43-49f7-85e5-c03a86705f6e", "Q1 2025 call"),
    ("2025-06-30", "https://ir.hubspot.com/static-files/6fee59b3-ed48-48c1-b0f2-c172df20388f", "Q2 2025 call"),
    ("2025-12-31", "https://ir.hubspot.com/static-files/16e62e09-ab4b-4839-8852-8b1bd09fad95", "Q4 2025 call"),
    ("2026-03-31", "https://ir.hubspot.com/static-files/a4c0bbe9-83ff-47b3-89f6-259fecf58a2e", "Q1 2026 call"),
]

# Sentences matching any of these patterns get logged (case-insensitive)
KEYWORDS = [
    r"dollar retention",
    r"net revenue retention",
    r"retention (?:held|remained|was|is|in)",
    r"NRR",
    r"net new customers",
    r"net customer additions",
    r"Average subscription revenue per customer",
    r"ASRPC",
    r"customers? (?:grew|ending|total|of)",
    r"churn",
]


def extract_text(url: str) -> str:
    r = requests.get(url, headers=UA, timeout=60)
    r.raise_for_status()
    ctype = r.headers.get("Content-Type", "")
    data = r.content
    if b"%PDF" in data[:1024]:
        from pdfminer.high_level import extract_text as pdf_text
        import io
        return pdf_text(io.BytesIO(data))
    # HTML fallback
    text = re.sub(r"<script.*?</script>", " ", data.decode("utf-8", "ignore"), flags=re.S)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return text


def sentences(text: str):
    text = re.sub(r"\s+", " ", text)
    return re.split(r"(?<=[.!?])\s+", text)


def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    log_lines = []
    for period, url, label in TRANSCRIPTS:
        try:
            text = extract_text(url)
        except Exception as e:
            log_lines.append(f"### {period} {label} ERROR: {e}")
            print(f"[ERR] {period} {label}: {e}")
            continue
        raw_path = os.path.join(RAW_DIR, f"{period}.txt")
        with open(raw_path, "w", encoding="utf-8") as f:
            f.write(text)
        pat = re.compile("|".join(KEYWORDS), re.I)
        hits = [s for s in sentences(text) if pat.search(s)]
        log_lines.append(f"### {period} {label}  url={url}  chars={len(text)}  hits={len(hits)}")
        for h in hits:
            log_lines.append(f"  - {h.strip()}")
        print(f"[OK] {period} {label}: {len(text)} chars, {len(hits)} matched sentences")
    with open(OUT_LOG, "w", encoding="utf-8") as f:
        f.write("\n".join(log_lines) + "\n")
    print(f"\nWrote {OUT_LOG}")


if __name__ == "__main__":
    main()