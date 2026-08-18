"""Phase 1 verification: inspect the ingested DuckDB and run the spot-check.

The spot-check compares the ingested financials_quarterly + financials_meta
against ground truth compiled from primary sources (earnings releases and the
restating 10-Q). This is the user's Phase 1 checkpoint: the check must pass
against the DuckDB output, not just the raw JSON.
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "processed" / "fpa.duckdb"

# (period_end, column, expected_thousands, source_note, tolerance_thousands)
# Tolerance: 0.5 for exact figures; 50 for PR figures rounded to 0.1M
# (e.g. "$60.1M" = 60,063K rounded; "$222.8M" = 222,755K rounded).
GROUND_TRUTH = [
    # 2019-Q1 (early period; Q1 2019 earnings release)
    ("2019-03-31", "revenue", 151_798, "Q1 2019 PR", 0.5),
    ("2019-03-31", "gross_profit", 122_220, "Q1 2019 PR", 0.5),
    ("2019-03-31", "net_income", -11_100, "Q1 2019 PR", 0.5),
    ("2019-03-31", "total_assets", 1_370_125, "Q1 2019 10-Q", 0.5),
    ("2019-03-31", "stockholders_equity", 599_003, "Q1 2019 10-Q", 0.5),
    ("2019-03-31", "op_cash_flow", 37_716, "Q1 2019 PR (GAAP operating cash flow)", 0.5),
    # 2022-Q3 (mid period; Q3 2022 earnings release)
    ("2022-09-30", "revenue", 443_958, "Q3 2022 PR", 0.5),
    ("2022-09-30", "gross_profit", 361_831, "Q3 2022 PR", 0.5),
    ("2022-09-30", "net_income", -31_411, "Q3 2022 PR", 0.5),
    ("2022-09-30", "total_assets", 2_296_919, "Q3 2022 10-Q", 0.5),
    ("2022-09-30", "stockholders_equity", 906_697, "Q3 2022 10-Q", 0.5),
    ("2022-09-30", "op_cash_flow", 60_100, "Q3 2022 PR ($60.1M; 10-Q YTD diff = 60,063)", 50),
    # 2023-Q3 (RESTATED period; Q3 2024 10-Q restated comparatives)
    ("2023-09-30", "revenue", 557_557, "Q3 2024 10-Q restated", 0.5),
    ("2023-09-30", "gross_profit", 471_917, "Q3 2024 10-Q restated (was 470,031)", 0.5),
    ("2023-09-30", "net_income", -3_577, "Q3 2024 10-Q restated (was -5,463)", 0.5),
    ("2023-09-30", "operating_income", -18_556, "Q3 2024 10-Q restated (was -20,442)", 0.5),
    ("2023-09-30", "stockholders_equity", 1_199_384, "Q3 2024 10-Q restated (was 1,186,339)", 0.5),
    # 2026-Q2 (most recent; Q2 2026 earnings release)
    ("2026-06-30", "revenue", 911_740, "Q2 2026 PR", 0.5),
    ("2026-06-30", "gross_profit", 750_861, "Q2 2026 PR", 0.5),
    ("2026-06-30", "net_income", 43_338, "Q2 2026 PR (NOT 43,319 = operating income)", 0.5),
    ("2026-06-30", "total_assets", 3_504_395, "Q2 2026 10-Q", 0.5),
    ("2026-06-30", "stockholders_equity", 1_656_728, "Q2 2026 10-Q", 0.5),
    ("2026-06-30", "op_cash_flow", 222_800, "Q2 2026 PR ($222.8M; 10-Q YTD diff = 222,755)", 50),
    ("2026-06-30", "cost_of_revenue", 160_879, "Q2 2026 PR (total cost of revenues)", 0.5),
]


def main() -> int:
    con = duckdb.connect(str(DB), read_only=True)

    print("=== Coverage ===")
    n_periods = con.execute("SELECT COUNT(*) FROM financials_quarterly").fetchone()[0]
    print(f"periods: {n_periods} (expect 30)")
    missing = con.execute(
        "SELECT COUNT(*) FROM financials_quarterly WHERE revenue IS NULL"
    ).fetchone()[0]
    print(f"rows with NULL revenue: {missing} (expect 0)")

    print("\n=== Derived cells by method ===")
    for r in con.execute(
        "SELECT derivation_method, COUNT(*) FROM financials_meta "
        "WHERE source = 'derived' GROUP BY 1 ORDER BY 2 DESC"
    ).fetchall():
        print(f"  {r[0]}: {r[1]}")

    print("\n=== Spot-check vs primary sources ===")
    fails = 0
    for period, col, expected, note, tol in GROUND_TRUTH:
        row = con.execute(
            f"SELECT {col} FROM financials_quarterly WHERE period_end = ?", [period]
        ).fetchone()
        got = row[0] if row else None
        ok = got is not None and abs(got - expected) <= tol
        if not ok:
            fails += 1
        print(f"  {'PASS' if ok else 'FAIL'} {period} {col}: got {got}, expect {expected} ({note})")

    print(f"\n=== Result: {len(GROUND_TRUTH) - fails}/{len(GROUND_TRUTH)} PASS ===")

    print("\n=== Provenance sample (derived cells) ===")
    for r in con.execute(
        "SELECT period_end, tag, source, derivation_method, filed_date, form "
        "FROM financials_meta WHERE source = 'derived' ORDER BY period_end LIMIT 8"
    ).fetchall():
        print("  ", r)

    print("\n=== Known gaps (documented) ===")
    for r in con.execute(
        "SELECT period_end, tag FROM financials_meta WHERE source = 'derived' AND tag LIKE '%Convertible%' "
        "UNION "
        "SELECT period_end, 'long_term_debt' FROM financials_quarterly WHERE long_term_debt IS NULL "
        "ORDER BY 1 LIMIT 25"
    ).fetchall():
        print("  ", r)

    con.close()
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())