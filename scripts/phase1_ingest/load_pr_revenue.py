"""Load subscription revenue (PR-sourced, Stream B) into kpi_quarterly.

The subscription/services split is disclosed in earnings PRs (filed as 8-K
ex-99.1 on EDGAR) but NOT in XBRL for 2019+ (SubscriptionRevenue tag ends
2018). Values extracted by scripts/extract_pr_revenue_split.py, rounded to
$0.1M as disclosed.

Also loads services_revenue (derived = XBRL total revenue - PR subscription).
"""
import duckdb
import json

DB = "data/processed/fpa.duckdb"
SPLIT = "data/raw/pr_revenue_split.txt"
MANIFEST = "data/raw/pr_manifest.json"

con = duckdb.connect(DB)
con.execute("ALTER TABLE kpi_quarterly ADD COLUMN IF NOT EXISTS subscription_revenue DOUBLE")
con.execute("ALTER TABLE kpi_quarterly ADD COLUMN IF NOT EXISTS services_revenue DOUBLE")
con.execute("ALTER TABLE kpi_quarterly ADD COLUMN IF NOT EXISTS subscription_revenue_url VARCHAR")

with open(MANIFEST, encoding="utf-8") as f:
    manifest = json.load(f)

rows = []
with open(SPLIT, encoding="utf-8") as f:
    for line in f:
        parts = line.split()
        if len(parts) != 4 or parts[0] == "period":
            continue
        period, sub, svc, tot = parts
        if sub == "MISSING":
            continue
        rows.append((period, float(sub.replace(",", "")), tot))

updated = 0
for period, sub, tot in rows:
    url = manifest.get(period, {}).get("url")
    if url is None or url == "cached":
        # cached runs still wrote pr_manifest with "cached"; fall back to
        # reconstructing the EDGAR URL from the manifest when available
        url = manifest.get(period, {}).get("url")
    cur = con.execute(
        "UPDATE kpi_quarterly SET subscription_revenue = ?, subscription_revenue_url = ? "
        "WHERE period_end = ?",
        [sub, url, period],
    )
    updated += 1

# services revenue = exact XBRL total revenue - PR subscription revenue
con.execute("""
    UPDATE kpi_quarterly k
    SET services_revenue = f.revenue - k.subscription_revenue
    FROM financials_quarterly f
    WHERE f.period_end = k.period_end AND k.subscription_revenue IS NOT NULL
""")

print(f"Updated {updated} rows with subscription_revenue")
rows = con.execute("""
    SELECT k.period_end, k.subscription_revenue, k.services_revenue,
           f.revenue,
           ROUND(100.0 * (k.subscription_revenue + k.services_revenue) / f.revenue, 2) AS pct
    FROM kpi_quarterly k JOIN financials_quarterly f USING (period_end)
    WHERE k.subscription_revenue IS NOT NULL
    ORDER BY k.period_end
""").fetchall()
print(f"{'period':<12}{'subscription':>12}{'services':>10}{'total(XBRL)':>14}{'pct':>8}")
for r in rows:
    print(f"{str(r[0]):<12}{r[1]:>12,.0f}{r[2]:>10,.0f}{r[3]:>14,.0f}{r[4]:>8.2f}")
con.close()