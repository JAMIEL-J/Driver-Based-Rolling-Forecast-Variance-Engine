"""Stream A ingestion — SEC Company Facts JSON -> DuckDB.

Implements the Phase 0 locked rules:
  - Restatement-aware dedupe: key on (start, end) [flow] or end [point-in-time];
    when values differ across filings, the most recent filing wins.
  - Tag fallback chains: some lines are tagged under different us-gaap tags over
    time (CostOfRevenue -> CostOfGoodsAndServicesSold after ASC 606; EPS ->
    EarningsPerShareBasicAndDiluted pre-2020; InterestExpense ->
    InterestExpenseNonoperating from 2024). Each column tries its chain in order.
  - YTD differencing: cash-flow / D&A / SBC figures are tagged as year-to-date
    durations only. Where no true quarterly (80-95 day) entry exists,
    quarterly = YTD(period) - YTD(previous quarter end), flagged derived.
  - Q4 derivation: where the 10-K only tags the annual duration, Q4 =
    annual - Q1 - Q2 - Q3, flagged derived.
  - Unit consistency: asserts each used tag has a single unit; fails loudly.
  - Values stored in thousands of USD (EPS in USD/share).

Known gap (documented, not hidden): HubSpot's noncurrent convertible notes
from 2022+ are tagged with a custom `hubs:ConvertibleSeniorNotesNetOfCurrentPortion`
extension that the Company Facts API does not return. `long_term_debt` is
populated through 2021-12-31 only; the Phase 2 3-statement model must treat
post-2021 noncurrent debt as flat or pull it from 10-Q balance sheets manually.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import duckdb

try:
    from .schema import ALL_DDL
except ImportError:  # running as a plain script
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from fpa.schema import ALL_DDL

# column -> (tag chain, kind). First tag in the chain with data for a period wins.
# kind: 'flow' (duration) | 'point' (point-in-time)
TAG_SET: dict[str, tuple[list[str], str]] = {
    "revenue": (["RevenueFromContractWithCustomerExcludingAssessedTax"], "flow"),
    "cost_of_revenue": (["CostOfGoodsAndServicesSold", "CostOfRevenue"], "flow"),
    "gross_profit": (["GrossProfit"], "flow"),
    "research_development": (["ResearchAndDevelopmentExpense"], "flow"),
    "sales_marketing": (["SellingAndMarketingExpense"], "flow"),
    "general_admin": (["GeneralAndAdministrativeExpense"], "flow"),
    "operating_income": (["OperatingIncomeLoss"], "flow"),
    "interest_expense": (["InterestExpense", "InterestExpenseNonoperating"], "flow"),
    "interest_income": (["InvestmentIncomeInterest"], "flow"),
    "net_income": (["NetIncomeLoss"], "flow"),
    "eps_diluted": (["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted"], "flow"),
    "cash_equivalents": (["CashAndCashEquivalentsAtCarryingValue"], "point"),
    "short_term_investments": (["AvailableForSaleSecuritiesDebtSecuritiesCurrent"], "point"),
    "accounts_receivable": (["AccountsReceivableNetCurrent"], "point"),
    "total_assets": (["Assets"], "point"),
    "accounts_payable": (["AccountsPayableCurrent"], "point"),
    "deferred_revenue": (["ContractWithCustomerLiabilityCurrent"], "point"),
    "long_term_debt": (["ConvertibleLongTermNotesPayable"], "point"),
    "convertible_notes_current": (["ConvertibleNotesPayableCurrent"], "point"),
    "stockholders_equity": (["StockholdersEquity"], "point"),
    "total_liabilities": (["Liabilities"], "point"),
    "op_cash_flow": (["NetCashProvidedByUsedInOperatingActivities"], "flow"),
    "inv_cash_flow": (["NetCashProvidedByUsedInInvestingActivities"], "flow"),
    "fin_cash_flow": (["NetCashProvidedByUsedInFinancingActivities"], "flow"),
    "depreciation_amortization": (["DepreciationDepletionAndAmortization"], "flow"),
    "share_based_comp": (["ShareBasedCompensation"], "flow"),
    "cf_deferred_revenue": (["IncreaseDecreaseInContractWithCustomerLiability"], "flow"),
    "cf_accounts_receivable": (["IncreaseDecreaseInAccountsReceivable"], "flow"),
    "cf_accounts_payable": (["IncreaseDecreaseInAccountsPayable"], "flow"),
    "cf_accrued_liabilities": (["IncreaseDecreaseInAccruedLiabilitiesAndOtherOperatingLiabilities"], "flow"),
    "cf_prepaid_other_assets": (["IncreaseDecreaseInPrepaidDeferredExpenseAndOtherAssets"], "flow"),
    "cf_deferred_compensation": (["IncreaseDecreaseInDeferredCompensation"], "flow"),
    "cf_amort_sales_commissions": (["AmortizationOfDeferredSalesCommissions"], "flow"),
    "cf_amort_financing_costs": (["AmortizationOfFinancingCostsAndDiscounts"], "flow"),
    "cf_deferred_income_tax": (["DeferredIncomeTaxExpenseBenefit"], "flow"),
    "capex": (["PaymentsToAcquirePropertyPlantAndEquipment"], "flow"),
    "capex_software": (["PaymentsToDevelopSoftware"], "flow"),
}

QUARTERLY_DUR_DAYS = (80, 95)  # true quarterly duration window


def quarter_ends(start: str, end: str) -> list[date]:
    """All quarter-end dates from start (inclusive) to end (inclusive)."""
    out = []
    y, m = int(start[:4]), int(start[5:7])
    ey, em = int(end[:4]), int(end[5:7])
    while (y, m) <= (ey, em):
        q_end_month = ((m - 1) // 3) * 3 + 3  # 3, 6, 9, 12
        out.append(date(y, q_end_month, {3: 31, 6: 30, 9: 30, 12: 31}[q_end_month]))
        m += 3
        if m > 12:
            m = 1
            y += 1
    return out


def load_companyfacts(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def entries_for(tag_data: dict) -> list[dict]:
    """Flatten all entries across units, tagged with their unit."""
    out = []
    for unit, entries in tag_data.get("units", {}).items():
        for e in entries:
            out.append({**e, "unit": unit})
    return out


def assert_unit_consistency(tag: str, entries: list[dict]) -> str:
    """Fail loudly if a tag's series uses more than one unit (Phase 0 rule #5)."""
    units = {e["unit"] for e in entries}
    if len(units) != 1:
        raise ValueError(
            f"UNIT DRIFT on tag {tag}: found units {sorted(units)} across the series. "
            "A scale change between filings would silently corrupt ratios — refusing to ingest."
        )
    return units.pop()


def extract_flow_quarterly(tag_data: dict, period_end: date) -> tuple[float | None, dict | None]:
    """True quarterly (80-95 day duration) value for a flow tag at period_end.

    Restatement-aware: among entries for the same (start, end), the most recent
    filing wins. Returns (value_in_thousands, meta) or (None, None).
    """
    candidates = []
    for e in entries_for(tag_data):
        if e.get("end") != period_end.isoformat() or not e.get("start"):
            continue
        if e.get("start") == e.get("end"):
            continue
        start_d = date.fromisoformat(e["start"])
        dur = (period_end - start_d).days
        if QUARTERLY_DUR_DAYS[0] <= dur <= QUARTERLY_DUR_DAYS[1]:
            candidates.append(e)
    if not candidates:
        return None, None
    best = max(candidates, key=lambda e: e.get("filed") or "")
    return best["val"] / 1000.0, best


def extract_ytd(tag_data: dict, period_end: date) -> tuple[float | None, dict | None]:
    """Year-to-date value (start = Jan 1 of the year) ending at period_end."""
    candidates = [
        e for e in entries_for(tag_data)
        if e.get("start") == f"{period_end.year}-01-01"
        and e.get("end") == period_end.isoformat()
    ]
    if not candidates:
        return None, None
    best = max(candidates, key=lambda e: e.get("filed") or "")
    return best["val"] / 1000.0, best


def extract_annual(tag_data: dict, year: int) -> tuple[float | None, dict | None]:
    """Annual (Jan 1 -> Dec 31) value for a flow tag in `year`; latest filing wins."""
    candidates = [
        e for e in entries_for(tag_data)
        if e.get("start") == f"{year}-01-01" and e.get("end") == f"{year}-12-31"
    ]
    if not candidates:
        return None, None
    best = max(candidates, key=lambda e: e.get("filed") or "")
    return best["val"] / 1000.0, best


def extract_point_in_time(tag_data: dict, period_end: date) -> tuple[float | None, dict | None]:
    """Point-in-time value (balance sheet) at period_end; latest filing wins."""
    candidates = [
        e for e in entries_for(tag_data)
        if e.get("end") == period_end.isoformat() and not e.get("start")
    ]
    if not candidates:
        return None, None
    best = max(candidates, key=lambda e: e.get("filed") or "")
    return best["val"] / 1000.0, best


def extract_flow_value(tag_data: dict, period_end: date, year: int, q: int):
    """Best-effort quarterly value for a flow tag at period_end.

    Resolution order:
      1. true quarterly duration (80-95 days)
      2. YTD differencing: quarterly = YTD(period) - YTD(previous quarter end)
      3. Q4 derivation: annual - Q1 - Q2 - Q3

    Returns (value, source, derivation_method, meta).
    """
    val, meta = extract_flow_quarterly(tag_data, period_end)
    if val is not None:
        return val, "xbrl_api", None, meta

    # YTD differencing
    ytd, ytd_meta = extract_ytd(tag_data, period_end)
    if ytd is not None and q > 1:
        prev = date(year, (q - 2) * 3 + 3, {3: 31, 6: 30, 9: 30, 12: 31}[(q - 2) * 3 + 3])
        ytd_prev, _ = extract_ytd(tag_data, prev)
        if ytd_prev is not None:
            return ytd - ytd_prev, "derived", "ytd_difference", ytd_meta

    # Q4 derivation: annual - Q1 - Q2 - Q3
    if q == 4:
        annual, annual_meta = extract_annual(tag_data, year)
        if annual is not None:
            parts = [
                extract_flow_value(tag_data, date(year, 3, 31), year, 1)[0],
                extract_flow_value(tag_data, date(year, 6, 30), year, 2)[0],
                extract_flow_value(tag_data, date(year, 9, 30), year, 3)[0],
            ]
            if None not in parts:
                return annual - parts[0] - parts[1] - parts[2], "derived", \
                    "annual_minus_first_three_quarters", annual_meta
    return None, None, None, None


def ingest_stream_a(companyfacts_path: Path, db_path: Path) -> dict:
    """Run the full Stream A ingestion. Returns a summary dict."""
    data = load_companyfacts(companyfacts_path)
    gaap = data["facts"]["us-gaap"]

    periods = quarter_ends("2019-03-31", "2026-09-30")
    summary = {"periods": len(periods), "derived": 0, "missing": [], "units": {}, "tags_used": {}}

    rows: dict[date, dict] = {p: {"fiscal_year": p.year, "fiscal_quarter": (p.month - 1) // 3 + 1}
                              for p in periods}
    meta_rows: list[tuple] = []

    for col, (tag_chain, kind) in TAG_SET.items():
        tag_data_by_name = {}
        for tag in tag_chain:
            td = gaap.get(tag)
            if td is not None:
                tag_data_by_name[tag] = td
                unit = assert_unit_consistency(tag, entries_for(td))
                summary["units"][tag] = unit
        if not tag_data_by_name:
            summary["missing"].append(col)
            continue

        for period in periods:
            year, q = period.year, (period.month - 1) // 3 + 1
            val = source = method = meta = used_tag = None
            # try each tag in the chain in order until one yields a value
            for tag, td in tag_data_by_name.items():
                if kind == "point":
                    v, m = extract_point_in_time(td, period)
                    src, meth = ("xbrl_api", None) if m else (None, None)
                else:
                    v, m = extract_flow_quarterly(td, period)
                    src, meth = ("xbrl_api", None) if m else (None, None)
                    if v is None and q > 1:
                        # YTD differencing: quarterly = YTD(period) - YTD(prev Q)
                        ytd, ytd_meta = extract_ytd(td, period)
                        if ytd is not None:
                            prev_q_end = date(year, (q - 2) * 3 + 3,
                                              {3: 31, 6: 30, 9: 30, 12: 31}[(q - 2) * 3 + 3])
                            ytd_prev, _ = extract_ytd(td, prev_q_end)
                            if ytd_prev is not None:
                                v = ytd - ytd_prev
                                src, meth, m = "derived", "ytd_difference", ytd_meta
                    if v is None and q == 4:
                        annual, annual_meta = extract_annual(td, year)
                        if annual is not None:
                            q1 = extract_flow_value(td, date(year, 3, 31), year, 1)[0]
                            q2 = extract_flow_value(td, date(year, 6, 30), year, 2)[0]
                            q3 = extract_flow_value(td, date(year, 9, 30), year, 3)[0]
                            if None not in (q1, q2, q3):
                                v = annual - q1 - q2 - q3
                                src, meth, m = "derived", "annual_minus_first_three_quarters", annual_meta
                if v is not None:
                    val, source, method, meta, used_tag = v, src, meth, m, tag
                    break

            if val is None:
                summary["missing"].append(f"{col}@{period.isoformat()}")
                continue
            rows[period][col] = val
            if method:
                summary["derived"] += 1
            meta_rows.append((
                period.isoformat(), used_tag or tag_chain[0],
                source, method,
                summary["units"].get(used_tag or tag_chain[0], "USD"),
                meta.get("filed") if meta else None, meta.get("form") if meta else None,
            ))

    con = duckdb.connect(str(db_path))
    for ddl in ALL_DDL:
        con.execute(ddl)
    for col in TAG_SET:
        con.execute(f"ALTER TABLE financials_quarterly ADD COLUMN IF NOT EXISTS {col} DOUBLE")
    con.execute("DELETE FROM financials_quarterly")
    con.execute("DELETE FROM financials_meta")

    cols = ["period_end", "fiscal_year", "fiscal_quarter"] + list(TAG_SET.keys())
    for period, row in rows.items():
        con.execute(
            f"INSERT INTO financials_quarterly ({', '.join(cols)}) VALUES ({', '.join(['?'] * len(cols))})",
            [period.isoformat()] + [row.get(c) for c in cols[1:]],
        )
    con.executemany(
        """INSERT OR REPLACE INTO financials_meta
           (period_end, tag, source, derivation_method, unit, filed_date, form)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        meta_rows,
    )
    con.close()
    return summary


if __name__ == "__main__":
    import sys

    root = Path(__file__).resolve().parents[2]
    s = ingest_stream_a(
        root / "data" / "raw" / "companyfacts_CIK0001404655.json",
        root / "data" / "processed" / "fpa.duckdb",
    )
    print(json.dumps(s, indent=2, default=str))
    sys.exit(0)