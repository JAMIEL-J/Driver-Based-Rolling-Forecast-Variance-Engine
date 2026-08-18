"""Load Stream B KPIs into kpi_quarterly.

Manual compilation (GEMINI.md constraint #2): every figure below was read from
the linked earnings release (audit trail: data/raw/kpi_extract_raw.txt, produced
by scripts/phase0_data_acquisition/fetch_kpi_prs.py). Values are end-of-period customer counts and
quarterly ASRPC as disclosed in each release.

- net_new_customers is DERIVED (period-over-period customer count difference),
  flagged source='derived' with derivation_method.
- nrr / dollar_retention_low / dollar_retention_high are NULL: HubSpot's
  earnings releases do not disclose retention metrics (verified across all
  30 releases in the window). Any churn estimate in Phase 2 must therefore be
  built on an explicitly documented assumption, not a fabricated disclosure.
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "processed" / "fpa.duckdb"

# period_end -> (customers, asrpc, source_url)
KPI_DATA = {
    "2019-03-31": (60_814, 9_811.0, "https://www.hubspot.com/company-news/hubspot-reports-q1-2019-results"),
    "2019-06-30": (64_836, 9_913.0, "https://www.sec.gov/Archives/edgar/data/1404655/000119312519214096/d786389dex991.htm"),
    "2019-09-30": (68_803, 9_992.0, "https://www.hubspot.com/company-news/hubspot-reports-q3-2019-results"),
    "2019-12-31": (73_483, 10_047.0, "https://www.hubspot.com/company-news/hubspot-reports-q4-and-full-year-2019-results"),
    "2020-03-31": (78_776, 10_018.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q1-2020-results"),
    "2020-06-30": (86_672, 9_466.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q2-2020-results"),
    "2020-09-30": (95_634, 9_669.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q3-2020-results"),
    "2020-12-31": (103_994, 9_758.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q4-and-full-year-2020-results"),
    "2021-03-31": (113_925, 9_886.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q1-2021-results"),
    "2021-06-30": (121_048, 10_198.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q2-2021-results"),
    "2021-09-30": (128_144, 10_536.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q3-2021-results"),
    "2021-12-31": (135_442, 10_875.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q4-and-full-year-2021-results"),
    "2022-03-31": (143_689, 11_030.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q1-2022-results"),
    "2022-06-30": (150_865, 11_198.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q2-2022-results"),
    "2022-09-30": (158_905, 11_233.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q3-2022-results"),
    "2022-12-31": (167_386, 11_231.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q4-and-full-year-2022-results"),
    "2023-03-31": (177_298, 11_365.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q1-2023-results"),
    "2023-06-30": (184_924, 11_432.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q2-2023-results"),
    "2023-09-30": (194_098, 11_520.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q3-2023-results"),
    "2023-12-31": (205_091, 11_365.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q4-and-full-year-2023-results"),
    "2024-03-31": (216_840, 11_447.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q1-2024-results"),
    "2024-06-30": (228_054, 11_215.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q2-2024-results"),
    "2024-09-30": (238_128, 11_235.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q3-2024-results"),
    "2024-12-31": (247_939, 11_312.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q4-and-full-year-2024-results"),
    "2025-03-31": (258_258, 11_038.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q1-2025-results"),
    "2025-06-30": (267_982, 11_310.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q2-2025-results"),
    "2025-09-30": (278_880, 11_578.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q3-2025-results"),
    "2025-12-31": (288_706, 11_683.0, "https://www.sec.gov/Archives/edgar/data/1404655/000119312526046563/hubs-ex99_1.htm"),
    "2026-03-31": (299_458, 11_722.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-strong-q1-2026-results"),
    "2026-06-30": (306_446, 11_800.0, "https://ir.hubspot.com/news-releases/news-release-details/hubspot-reports-q2-2026-results"),
}


def main() -> int:
    con = duckdb.connect(str(DB))
    con.execute("DELETE FROM kpi_quarterly")
    con.execute("DELETE FROM derived_metrics")

    periods = sorted(KPI_DATA)
    prev_customers = None
    for period in periods:
        year, q = int(period[:4]), (int(period[5:7]) - 1) // 3 + 1
        customers, asrpc, url = KPI_DATA[period]
        net_new = (customers - prev_customers) if prev_customers is not None else None
        con.execute(
            """INSERT INTO kpi_quarterly
               (period_end, fiscal_year, fiscal_quarter, customer_count, net_new_customers,
                asrpc, nrr, dollar_retention_low, dollar_retention_high, source, source_url)
               VALUES (?, ?, ?, ?, ?, ?, NULL, NULL, NULL, 'manual', ?)""",
            [period, year, q, customers, net_new, asrpc, url],
        )
        if net_new is not None:
            con.execute(
                """INSERT INTO derived_metrics (period_end, metric, value, derivation_method, basis)
                   VALUES (?, 'net_new_customers', ?, 'customer_count_difference',
                           'customer_count(period) - customer_count(prev period)')""",
                [period, net_new],
            )
        prev_customers = customers

    n = con.execute("SELECT COUNT(*) FROM kpi_quarterly").fetchone()[0]
    nulls = con.execute(
        "SELECT COUNT(*) FROM kpi_quarterly WHERE customer_count IS NULL OR asrpc IS NULL OR source_url IS NULL"
    ).fetchone()[0]
    print(f"kpi_quarterly rows: {n} (expect 30); rows with NULL required fields: {nulls} (expect 0)")
    con.close()
    return 0 if n == 30 and nulls == 0 else 1


if __name__ == "__main__":
    sys.exit(main())