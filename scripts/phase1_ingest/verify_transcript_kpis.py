"""Cross-check Stream B KPIs in the DB against values stated on earnings calls.

Calls round figures (customers ~1,000; net adds ~100; ASRPC ~$100), so checks
use tolerances. This validates that the PR-extracted Stream B series agrees
with the independently-stated call figures for the same quarters.

Source: data/raw/transcript_kpi_extract.txt (official HubSpot IR transcripts).
"""
import duckdb
import sys

DB = "data/processed/fpa.duckdb"

# period_end -> (customers_stated, net_adds_stated, asrpc_stated)
CALLS = [
    ("2021-12-31", 135_000, 7_300, 10_875),
    ("2022-03-31", 143_000, 8_200, 11_000),
    ("2022-06-30", 150_000, 7_100, 11_200),
    ("2022-09-30", 160_000, 8_000, 11_200),
    ("2022-12-31", 167_000, 8_400, 11_200),
    ("2023-03-31", 177_000, 9_900, 11_400),
    ("2023-06-30", 184_000, 7_600, 11_400),
    ("2023-09-30", 194_000, 9_100, 11_500),
    ("2023-12-31", 205_000, 11_000, 11_400),
    ("2024-03-31", 215_000, 11_700, 11_400),
    ("2024-06-30", 228_000, 11_200, 11_200),
    ("2024-09-30", 238_000, 10_000, 11_200),
    ("2024-12-31", 248_000, 9_800, 11_300),
    ("2025-03-31", 258_000, 10_000, 11_000),
    ("2025-06-30", 268_000, 9_700, 11_300),
    ("2025-09-30", 279_000, 10_900, 11_600),
    ("2025-12-31", 288_000, 9_800, 11_700),
    ("2026-03-31", 300_000, 10_800, 11_700),
    ("2026-06-30", 306_000, 7_000, 11_800),
]

# Calls use floor language ("over 215,000 customers", "over 10,000 net
# additions") plus rounding (customers ~1,000; net adds ~100; ASRPC ~$100).
# Tolerances = rounding + a band above the stated floor.
TOL_CUSTOMERS = 2_500
TOL_NET_ADD = 400
TOL_ASRPC = 150

con = duckdb.connect(DB, read_only=True)
fails = 0
print(f"{'period':<12}{'customers':>12}{'net_adds':>10}{'asrpc':>9}   result")
for period, c_c, n_c, a_c in CALLS:
    row = con.execute(
        "SELECT customer_count, net_new_customers, asrpc FROM kpi_quarterly WHERE period_end = ?",
        [period],
    ).fetchone()
    c_db, n_db, a_db = row
    ok = (abs(c_db - c_c) <= TOL_CUSTOMERS
          and abs(n_db - n_c) <= TOL_NET_ADD
          and abs(a_db - a_c) <= TOL_ASRPC)
    fails += 0 if ok else 1
    print(f"{period:<12}{c_db:>12,}{n_db:>10,}{a_db:>9,.0f}   {'PASS' if ok else 'FAIL'}")

print(f"\n{'PASS' if fails == 0 else 'FAIL'} — {len(CALLS) - fails}/{len(CALLS)} transcript KPI cross-checks")
con.close()
sys.exit(1 if fails else 0)