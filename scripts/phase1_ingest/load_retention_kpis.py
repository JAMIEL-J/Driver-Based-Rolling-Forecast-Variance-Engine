"""Load retention KPIs (NRR, customer dollar retention) from HubSpot earnings-call
transcripts into kpi_quarterly.

Source: official HubSpot IR transcripts (ir.hubspot.com/static-files/...), the
citable public source for metrics NOT disclosed in press releases. PRs do not
contain NRR / dollar retention (verified: Q4 2025 PR has no retention language).

Basis notes:
  - nrr: exact value where management disclosed a number; NULL otherwise
    (qualitative quarters are documented in data/raw/transcript_kpi_extract.txt).
  - dollar_retention_low/high: "high 80s" band interpreted as 86-89.
    Explicitly stated 2022-Q2 onward ("gross retention remained really solid in
    the high 80s, which is the range that we've been talking about for a year or
    two now" — Q2 2022 call, Aug 2022). Anchored back to 2021-Q1/Q2 by the same
    statement plus "customer dollar retention ... moved up pretty meaningfully
    over the last 12 to 18 months" (Q4 2021 call, Feb 2022). 2020 quarters are
    left NULL (COVID disruption, pre-band).
"""
import duckdb

DB = "data/processed/fpa.duckdb"

# period_end -> (nrr or None, dollar_retention_low or None, dollar_retention_high or None, transcript_url)
RETENTION = [
    # 2020: COVID disruption — NRR disclosed for Q2 only; dollar retention pre-band
    ("2020-03-31", None, None, None, "https://ir.hubspot.com/static-files/ae5a7f8e-a26a-4b1a-99dd-66d534491273"),
    ("2020-06-30", 90.0, None, None, "https://ir.hubspot.com/static-files/64b07cca-f2bd-49b4-a914-932f5ada5b73"),
    ("2020-09-30", None, None, None, "https://ir.hubspot.com/static-files/59d81663-6c7c-4f05-8759-57259d95c12b"),
    ("2020-12-31", None, None, None, "https://ir.hubspot.com/static-files/04fc3390-97c7-432a-ae3c-02c9323a5bbc"),
    # 2021: NRR qualitative ("above 110" target); dollar retention band anchored
    ("2021-03-31", None, 86.0, 89.0, "https://ir.hubspot.com/static-files/510b812b-a5aa-41a3-a071-4796043ad0da"),
    ("2021-06-30", None, 86.0, 89.0, "https://ir.hubspot.com/static-files/48d96ca5-803d-4bf5-be99-f2bc987df4d1"),
    ("2021-09-30", None, 86.0, 89.0, "https://ir.hubspot.com/static-files/a088ea4c-7498-4480-bd17-b50ec6adb55f"),
    ("2021-12-31", None, 86.0, 89.0, "https://ir.hubspot.com/static-files/5fb5006c-6fcf-48be-b068-724b61ccda3d"),
    # 2022: NRR exact from Q3; dollar retention explicitly "high 80s"
    ("2022-03-31", None, 86.0, 89.0, "https://ir.hubspot.com/static-files/78a2ab8a-40f4-499c-a580-336e1f3d6ae6"),
    ("2022-06-30", None, 86.0, 89.0, "https://ir.hubspot.com/static-files/cc036dae-a770-41a7-b5a6-c777d5f18565"),
    ("2022-09-30", 109.0, 86.0, 89.0, "https://ir.hubspot.com/static-files/65929f47-1d0b-4d37-9568-b9478182559f"),
    ("2022-12-31", 107.0, 86.0, 89.0, "https://ir.hubspot.com/static-files/069e93b2-9311-49be-ac42-b4fb3fac6d16"),
    # 2023
    ("2023-03-31", 104.0, 86.0, 89.0, "https://ir.hubspot.com/static-files/ac61d3bd-3df2-4121-9fd4-8035e92b4db2"),
    ("2023-06-30", 103.0, 86.0, 89.0, "https://ir.hubspot.com/static-files/1da7338e-de9a-41f7-9eff-7339876d1862"),
    ("2023-09-30", None, 86.0, 89.0, "https://ir.hubspot.com/static-files/d549b298-070d-42be-9b61-0d59ecb76b9b"),
    ("2023-12-31", None, 86.0, 89.0, "https://ir.hubspot.com/static-files/55c10705-853b-4fa2-a934-86b61c6aec64"),
    # 2024
    ("2024-03-31", 101.0, 86.0, 89.0, "https://ir.hubspot.com/static-files/7b9bd2b1-c857-42c6-9887-4ce9bf0d85ea"),
    ("2024-06-30", 102.0, 86.0, 89.0, "https://ir.hubspot.com/static-files/13f55f7e-ffeb-4d3c-b75c-8dfc09a86092"),
    ("2024-09-30", 102.0, 86.0, 89.0, "https://ir.hubspot.com/static-files/24c4ffc8-3a8f-4b6e-b15c-10363ea9b0a5"),
    ("2024-12-31", 104.0, 86.0, 89.0, "https://ir.hubspot.com/static-files/69db7b03-79a2-4a05-88ff-3c085107a3be"),
    # 2025
    ("2025-03-31", 102.0, 86.0, 89.0, "https://ir.hubspot.com/static-files/09358d7f-7b43-49f7-85e5-c03a86705f6e"),
    ("2025-06-30", 103.0, 86.0, 89.0, "https://ir.hubspot.com/static-files/6fee59b3-ed48-48c1-b0f2-c172df20388f"),
    ("2025-09-30", 103.0, 86.0, 89.0, "https://ir.hubspot.com/static-files/c60b41a6-d2a8-4cee-8b11-2f0bcd0a5692"),
    ("2025-12-31", 105.0, 86.0, 89.0, "https://ir.hubspot.com/static-files/16e62e09-ab4b-4839-8852-8b1bd09fad95"),
    # 2026
    ("2026-03-31", 103.0, 86.0, 89.0, "https://ir.hubspot.com/static-files/a4c0bbe9-83ff-47b3-89f6-259fecf58a2e"),
    ("2026-06-30", 102.0, 86.0, 89.0, "https://ir.hubspot.com/static-files/f868efed-4a81-4a8b-b0c9-a68cde86a345"),
]

con = duckdb.connect(DB)

# Ensure the retention source URL column exists
con.execute("ALTER TABLE kpi_quarterly ADD COLUMN IF NOT EXISTS retention_source_url VARCHAR")

updated = 0
for period, nrr, drl, drh, url in RETENTION:
    cur = con.execute(
        "UPDATE kpi_quarterly SET nrr = ?, dollar_retention_low = ?, "
        "dollar_retention_high = ?, retention_source_url = ? WHERE period_end = ?",
        [nrr, drl, drh, url, period],
    )
    updated += cur.fetchone()[0] if hasattr(cur, "fetchone") else 0

print(f"Updated {updated} rows in kpi_quarterly")

# Summary
rows = con.execute("""
    SELECT period_end, customer_count, asrpc, nrr, dollar_retention_low, dollar_retention_high
    FROM kpi_quarterly ORDER BY period_end
""").fetchall()
print(f"\n{'period':<12}{'customers':>10}{'asrpc':>8}{'nrr':>6}{'dollar_ret':>12}")
for r in rows:
    nrr = f"{r[3]:.1f}" if r[3] is not None else "  -"
    dr = f"{r[4]:.0f}-{r[5]:.0f}" if r[4] is not None else "   -"
    print(f"{str(r[0]):<12}{r[1]:>10,}{r[2]:>8,.0f}{nrr:>6}{dr:>12}")

con.close()