"""Extract subscription / services revenue from HubSpot earnings PRs.

PRs state the split in prose ("Subscription revenue was $829.0 million, up
21%..."). XBRL does not carry the split for 2019+ (SubscriptionRevenue tag
ends 2018), so this is the authoritative source for the driver-model identity
validation (ASRPC x avg customers ~= subscription revenue).

Output: data/raw/pr_revenue_split.txt (audit trail with per-quarter values)
"""
import os
import re
import json

PR_DIR = "data/raw/prs"
OUT = "data/raw/pr_revenue_split.txt"

# Patterns: "Subscription revenue was $829.0 million" / "of $829.0 million" /
# "to $829.0 million" / "Subscription revenue of $829.0M"
DOLLAR = r"\$([0-9][0-9,]*\.?[0-9]*)\s*(million|billion|M|m)"


def to_thousands(num_str, unit):
    n = float(num_str.replace(",", ""))
    if unit.lower().startswith("b"):
        return n * 1_000_000
    return n * 1_000  # million or M


def extract(text):
    plain = re.sub(r"<[^>]+>", " ", text)
    plain = re.sub(r"&#\d+;", " ", plain)
    plain = re.sub(r"&nbsp;?", " ", plain)
    plain = re.sub(r"\s+", " ", plain)

    def find(pattern):
        m = re.search(pattern, plain, re.I)
        if m:
            return to_thousands(m.group(1), m.group(2))
        return None

    sub = find(r"subscription revenue (?:was|of|grew|increased|totaled|totaled to|to)\s*" + DOLLAR)
    if sub is None:
        sub = find(r"subscription revenue\s*" + DOLLAR)
    svc = find(r"services (?:and other )?revenue (?:was|of|grew|increased|totaled|to)\s*" + DOLLAR)
    if svc is None:
        svc = find(r"services (?:and other )?revenue\s*" + DOLLAR)
    tot = find(r"total revenue (?:was|of|grew|increased|totaled|to)\s*" + DOLLAR)
    if tot is None:
        tot = find(r"total revenue\s*" + DOLLAR)
    return sub, svc, tot


def main():
    rows = []
    for f in sorted(os.listdir(PR_DIR)):
        if not f.endswith(".htm"):
            continue
        period = f[:10]
        with open(os.path.join(PR_DIR, f), encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        sub, svc, tot = extract(text)
        rows.append((period, sub, svc, tot))

    with open(OUT, "w", encoding="utf-8") as f:
        f.write(f"{'period':<12}{'subscription':>14}{'services':>12}{'total':>12}\n")
        for period, sub, svc, tot in rows:
            f.write(f"{period:<12}"
                    f"{f'{sub:,.0f}' if sub else 'MISSING':>14}"
                    f"{f'{svc:,.0f}' if svc else 'MISSING':>12}"
                    f"{f'{tot:,.0f}' if tot else 'MISSING':>12}\n")

    print(f"{'period':<12}{'subscription':>14}{'services':>12}{'total':>12}")
    for period, sub, svc, tot in rows:
        print(f"{period:<12}"
              f"{f'{sub:,.0f}' if sub else 'MISSING':>14}"
              f"{f'{svc:,.0f}' if svc else 'MISSING':>12}"
              f"{f'{tot:,.0f}' if tot else 'MISSING':>12}")
    missing = [r[0] for r in rows if r[1] is None]
    print(f"\n{len(rows)} quarters; subscription missing for: {missing or 'none'}")


if __name__ == "__main__":
    main()