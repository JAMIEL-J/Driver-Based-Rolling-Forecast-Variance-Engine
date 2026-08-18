"""Sensitivity of the Phase 4 conclusion to (a) decomposition convention and
(b) noise-floor value — the two places a result could be an artifact of choice.

(a) Price/volume/mix conventions. The revenue identity sub_rev = asrpc x avg
cust / 4000 gives gap = (Pa*Aa - Pf*F)/4000. The interaction term
cross = (A-F)(Pa-Pf)/4000 must be assigned somewhere:
    A: cross -> price   volume=(A-F)Pf, price=(Pa-Pf)A   (current, SKILL.md
       section 2 textbook: volume at forecast price, price at actual volume)
    B: cross -> volume  volume=(A-F)Pa, price=(Pa-Pf)F
    C: cross split 50/50
If the ranking (price > volume > mix) survives all three, the locked-question
answer is not an artifact of the convention choice.

(b) Noise-floor value. Signal counts per driver under floor multipliers
0.5x / 1x / 1.5x / 2x. If price stays dominant across the sweep, the
"clears the floor in 60% of the sample" claim did not depend on the exact
floor number.
"""
import csv
import statistics
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import duckdb
from fpa.drivers import estimate_trends, load_actuals
from fpa.variance import load_rolling_base, prev_period

ROOT = Path(__file__).resolve().parents[2]
con = duckdb.connect(str(ROOT / "data/processed/fpa.duckdb"), read_only=True)
full = load_actuals(con)
fcast = load_rolling_base()

by_asof = {}
for (as_of, pe) in fcast:
    by_asof.setdefault(as_of, []).append(pe)
for k in by_asof:
    by_asof[k].sort()

# gather raw pieces per pair: (A-F), (Pa-Pf), f_rev, f_asrpc
pairs = []
for as_of in sorted(by_asof):
    a = load_actuals(con, as_of=as_of)
    t = estimate_trends(a)
    for h, pe in enumerate(by_asof[as_of], start=1):
        f = fcast[(as_of, pe)]
        if full.revenue.get(pe) is None:
            continue
        prev = prev_period(pe)
        f_avg = (full.customers[prev] + f["customers"]) / 2.0
        a_avg = (full.customers[prev] + full.customers[pe]) / 2.0
        f_svc = f["services_rev"] / f["revenue"]
        mix = full.services_rev[pe] - full.sub_rev[pe] * f_svc / (1 - f_svc)
        pairs.append({
            "h": h, "f_rev": f["revenue"],
            "vol_A": (a_avg - f_avg) * f["asrpc"] / 4000.0,
            "price_A": (full.asrpc[pe] - f["asrpc"]) * a_avg / 4000.0,
            "vol_B": (a_avg - f_avg) * full.asrpc[pe] / 4000.0,
            "price_B": (full.asrpc[pe] - f["asrpc"]) * f_avg / 4000.0,
            "mix": mix,
        })
con.close()

print("=== (a) decomposition convention sensitivity — mean abs $K/quarter ===")
print(f"{'driver':<8} {'A cross->price':>15} {'B cross->volume':>16} {'C split 50/50':>14}")
for key, label in (("vol", "volume"), ("price", "price"), ("mix", "mix")):
    if key == "mix":
        vals = [abs(p["mix"]) for p in pairs]
        print(f"{label:<8} {statistics.fmean(vals):>15,.0f}"
              f"{'':>16}{'':>14}")
        continue
    va = [abs(p[f"{key}_A"]) for p in pairs]
    vb = [abs(p[f"{key}_B"]) for p in pairs]
    vc = [abs((p[f"{key}_A"] + p[f"{key}_B"]) / 2) for p in pairs]
    print(f"{label:<8} {statistics.fmean(va):>15,.0f}"
          f"{statistics.fmean(vb):>16,.0f}{statistics.fmean(vc):>14,.0f}")
print("(convention C = mean of A and B — the split convention by definition)")
cross = [abs(p["vol_A"] - p["vol_B"]) for p in pairs]
print(f"interaction term |A-B|: mean {statistics.fmean(cross):,.0f} $K/quarter"
      f" (max {max(cross):,.0f}) — vs price mean ~17,000")

# ranking per convention
for label, kvol, kprice in (("A", "vol_A", "price_A"),
                            ("B", "vol_B", "price_B"),
                            ("C", None, None)):
    if kvol is None:
        vols = [abs((p["vol_A"] + p["vol_B"]) / 2) for p in pairs]
        prices = [abs((p["price_A"] + p["price_B"]) / 2) for p in pairs]
    else:
        vols = [abs(p[kvol]) for p in pairs]
        prices = [abs(p[kprice]) for p in pairs]
    mixes = [abs(p["mix"]) for p in pairs]
    m = {"volume": statistics.fmean(vols), "price": statistics.fmean(prices),
         "mix": statistics.fmean(mixes)}
    order = sorted(m, key=m.get, reverse=True)
    print(f"convention {label} ranking: {' > '.join(order)}")

print("\n=== (b) noise-floor value sensitivity — signal quarter counts ===")
print(f"{'driver':<8}" + "".join(f" floor x{m:>4}: {0:>4}" for m in
                                 (0.5, 1.0, 1.5, 2.0)))
print(f"{'':<8}" + "".join(f" {'x'+str(m):>11}" for m in (0.5, 1.0, 1.5, 2.0)))
from fpa.variance import load_noise_floor
E = load_noise_floor()
for key, label in (("vol_A", "volume"), ("price_A", "price"), ("mix", "mix")):
    counts = []
    for mult in (0.5, 1.0, 1.5, 2.0):
        n = 0
        for p in pairs:
            floor = E["revenue"][p["h"]] / 100.0 * p["f_rev"] * mult
            c = p[key]
            if abs(c) >= floor:
                n += 1
        counts.append(n)
    print(f"{label:<8}" + "".join(f"{n:>11}" for n in counts))
print("(price must stay dominant at every multiplier for the conclusion to be floor-independent)")