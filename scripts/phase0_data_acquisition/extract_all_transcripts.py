"""Download ALL HubSpot earnings-call transcripts from the IR quarterly-results
page, auto-detect the fiscal period from the header, and extract KPI sentences.

Outputs:
  data/raw/transcripts/<period>.txt      — full extracted text
  data/raw/transcript_kpi_extract.txt    — matched sentences + source URLs
"""
import io
import os
import re
import requests

UA = {"User-Agent": "Driver-Based Rolling Forecast Engine research@example.com"}
RAW_DIR = "data/raw/transcripts"
OUT_LOG = "data/raw/transcript_kpi_extract.txt"

# All transcript URLs from https://ir.hubspot.com/financials/quarterly-results
TRANSCRIPT_URLS = [
    "a4c0bbe9-83ff-47b3-89f6-259fecf58a2e",  # Q1 2026
    "f868efed-4a81-4a8b-b0c9-a68cde86a345",
    "09358d7f-7b43-49f7-85e5-c03a86705f6e",  # Q1 2025
    "6fee59b3-ed48-48c1-b0f2-c172df20388f",  # Q2 2025
    "c60b41a6-d2a8-4cee-8b11-2f0bcd0a5692",
    "16e62e09-ab4b-4839-8852-8b1bd09fad95",  # Q4 2025
    "7b9bd2b1-c857-42c6-9887-4ce9bf0d85ea",
    "13f55f7e-ffeb-4d3c-b75c-8dfc09a86092",
    "24c4ffc8-3a8f-4b6e-b15c-10363ea9b0a5",  # Q3 2024
    "69db7b03-79a2-4a05-88ff-3c085107a3be",  # Q4 2024
    "ac61d3bd-3df2-4121-9fd4-8035e92b4db2",
    "1da7338e-de9a-41f7-9eff-7339876d1862",  # Q2 2023
    "d549b298-070d-42be-9b61-0d59ecb76b9b",
    "55c10705-853b-4fa2-a934-86b61c6aec64",  # Q4 2023
    "78a2ab8a-40f4-499c-a580-336e1f3d6ae6",
    "cc036dae-a770-41a7-b5a6-c777d5f18565",  # Q2 2022
    "65929f47-1d0b-4d37-9568-b9478182559f",
    "069e93b2-9311-49be-ac42-b4fb3fac6d16",  # Q4 2022
    "510b812b-a5aa-41a3-a071-4796043ad0da",
    "48d96ca5-803d-4bf5-be99-f2bc987df4d1",
    "a088ea4c-7498-4480-bd17-b50ec6adb55f",
    "5fb5006c-6fcf-48be-b068-724b61ccda3d",
    "ae5a7f8e-a26a-4b1a-99dd-66d534491273",
    "64b07cca-f2bd-49b4-a914-932f5ada5b73",
    "59d81663-6c7c-4f05-8759-57259d95c12b",
    "04fc3390-97c7-432a-ae3c-02c9323a5bbc",
]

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

PERIOD_RE = re.compile(
    r"(?:FQ|Q)([1-4])[,\s-]*(?:Fiscal Year\s*)?(20\d\d)"
    r"|(?:First|Second|Third|Fourth)\s+Quarter\s+(?:and\s+Full\s+Year\s+)?(20\d\d)",
    re.I,
)


def extract_text(url: str) -> str:
    r = requests.get(url, headers=UA, timeout=90)
    r.raise_for_status()
    data = r.content
    if b"%PDF" in data[:1024]:
        from pdfminer.high_level import extract_text as pdf_text
        return pdf_text(io.BytesIO(data))
    text = data.decode("utf-8", "ignore")
    text = re.sub(r"<script.*?</script>", " ", text, flags=re.S)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return text


def detect_period(text: str):
    head = text[:3000]
    m = PERIOD_RE.search(head)
    if not m:
        return None
    if m.group(1):
        q, y = int(m.group(1)), m.group(2)
    else:
        word = re.search(r"(First|Second|Third|Fourth)", m.group(0), re.I).group(1).lower()
        q = {"first": 1, "second": 2, "third": 3, "fourth": 4}[word]
        y = m.group(3)
    day = {1: 31, 2: 30, 3: 30, 4: 31}[q]
    return f"{y}-{int(q) * 3:02d}-{day}"


def sentences(text: str):
    text = re.sub(r"\s+", " ", text)
    return re.split(r"(?<=[.!?])\s+", text)


def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    log_lines = []
    for slug in TRANSCRIPT_URLS:
        url = f"https://ir.hubspot.com/static-files/{slug}"
        try:
            text = extract_text(url)
        except Exception as e:
            log_lines.append(f"### {slug} ERROR: {e}")
            print(f"[ERR] {slug}: {e}")
            continue
        period = detect_period(text)
        if period is None:
            log_lines.append(f"### {slug} PERIOD-UNKNOWN  head={text[:200]!r}")
            print(f"[??] {slug}: period not detected")
            continue
        raw_path = os.path.join(RAW_DIR, f"{period}.txt")
        with open(raw_path, "w", encoding="utf-8") as f:
            f.write(text)
        pat = re.compile("|".join(KEYWORDS), re.I)
        hits = [s for s in sentences(text) if pat.search(s)]
        log_lines.append(f"### {period}  url={url}  chars={len(text)}  hits={len(hits)}")
        for h in hits:
            log_lines.append(f"  - {h.strip()}")
        print(f"[OK] {period}: {len(text)} chars, {len(hits)} hits")
    with open(OUT_LOG, "w", encoding="utf-8") as f:
        f.write("\n".join(log_lines) + "\n")
    print(f"\nWrote {OUT_LOG}")


if __name__ == "__main__":
    main()