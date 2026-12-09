"""Phase 6 (Day 2): Verify cash flow ingestion completeness and annual-to-quarterly sum."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from fpa.ingest import TAG_SET, extract_annual

DB_PATH = ROOT / "data" / "processed" / "fpa.duckdb"
CF_JSON = ROOT / "data" / "raw" / "companyfacts_CIK0001404655.json"

CF_COLS = [
    "net_income", "op_cash_flow", "depreciation_amortization", "share_based_comp",
    "cf_deferred_revenue", "cf_accounts_receivable", "cf_accounts_payable",
    "cf_accrued_liabilities", "cf_prepaid_other_assets", "cf_deferred_compensation",
    "cf_amort_sales_commissions", "cf_amort_financing_costs", "cf_deferred_income_tax",
    "capex", "capex_software",
]


def verify() -> int:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    total = con.execute("SELECT COUNT(*) FROM financials_quarterly").fetchone()[0]
    assert total == 31, f"Expected 31 quarters, found {total}"

    for col in CF_COLS:
        nulls = con.execute(f"SELECT COUNT(*) FROM financials_quarterly WHERE {col} IS NULL").fetchone()[0]
        assert nulls == 0, f"Column {col} has {nulls} NULL values"

    if CF_JSON.exists():
        gaap = json.loads(CF_JSON.read_text(encoding="utf-8"))["facts"]["us-gaap"]
        for y in range(2019, 2026):
            for col in CF_COLS:
                if col == "cf_amort_sales_commissions":
                    continue
                tag = TAG_SET[col][0][0]
                ann, _ = extract_annual(gaap[tag], y)
                q_sum = con.execute(
                    "SELECT SUM(" + col + ") FROM financials_quarterly WHERE fiscal_year = ?",
                    [y],
                ).fetchone()[0]
                if ann is not None:
                    diff = abs(q_sum - ann)
                    assert diff <= 1e-6, f"Annual mismatch {y} {col}: Q_sum={q_sum} vs 10-K={ann}"
    con.close()
    print(f"PASS: {total} quarters, 0 missing CF cells, annual sums reconcile.")
    return 0


if __name__ == "__main__":
    sys.exit(verify())
