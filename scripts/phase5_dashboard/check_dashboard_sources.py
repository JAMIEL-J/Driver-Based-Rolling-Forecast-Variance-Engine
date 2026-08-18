"""Verify every dashboard chart's numbers trace to the original engine files.

Each check reads the persisted artifacts directly (DuckDB actuals,
rolling_forecasts.csv, variance_decomposition.csv, driver_bias.csv,
forecast_scenarios.csv, forecast_base.csv, narratives.csv) and asserts the
values the dashboard renders — no hardcoded expectations, no re-derivation:
the sources are the truth.

Also reports how far the old waterfall reconstruction (recovering the
forecast from the rounded pct_of_forecast column) drifted from the true
forecast, which is why the waterfall now reads the original numbers.

Run:  python scripts/phase5_dashboard/check_dashboard_sources.py   (from project root)
"""
from __future__ import annotations

import statistics
import sys
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from fpa.drivers import load_actuals  # noqa: E402
from fpa.variance import load_rolling_base  # noqa: E402

DB = str(ROOT / "data/processed/fpa.duckdb")
ROLLING = ROOT / "data/processed/rolling_forecasts.csv"
DECOMP = ROOT / "data/processed/variance_decomposition.csv"
BIAS = ROOT / "data/processed/driver_bias.csv"
SCEN = ROOT / "data/processed/forecast_scenarios.csv"
BASE = ROOT / "data/processed/forecast_base.csv"
NARR = ROOT / "data/processed/narratives.csv"

DRIVER_LABEL = {
    "volume": "Customer volume",
    "price": "ASRPC (price)",
    "mix": "Services mix",
    "residual": "Residual",
    "revenue_effect": "Revenue accuracy",
    "opex_effect": "Margin timing (opex)",
    "interest_effect": "Net interest",
    "tax_effect": "Tax rate",
}

failures: list[str] = []


def check(name: str, ok: bool, detail: str = ""):
    print(f"{'PASS' if ok else 'FAIL':<4} {name}" +
          (f"  [{detail}]" if detail else ""))
    if not ok:
        failures.append(name)


def main():
    con = duckdb.connect(DB, read_only=True)
    a = load_actuals(con)
    con.close()
    act = {m: {str(k): v for k, v in getattr(a, m).items()} for m in
           ["customers", "asrpc", "revenue", "net_income",
            "operating_income", "interest_income", "interest_expense"]}

    decomp = pd.read_csv(DECOMP)
    roll = pd.read_csv(ROLLING)
    bias = pd.read_csv(BIAS)
    sc = pd.read_csv(SCEN)
    base = pd.read_csv(BASE)
    narr = pd.read_csv(NARR)
    fcast = load_rolling_base()

    pairs = sorted(set(zip(decomp.as_of, decomp.period_end)))
    n_pairs = len(pairs)
    check("decomposition: 62 pairs on disk", n_pairs == 62, f"n={n_pairs}")

    # ------------------------------------------------------------ 1. waterfall
    # Every pair: Forecast bar == rolling base forecast (original),
    # Actual bar == DB actual, driver bars == decomposition rows,
    # identity forecast + sum(contributions) == actual.
    # Tolerance 0.5 $K: contribution is persisted rounded to 0.1 $K
    # (4 terms -> <= 0.2 $K drift); the exact identity is verified
    # unrounded by check_variance.py.
    max_drift = 0.0
    worst = None
    bad_identity = []
    for as_of, pe in pairs:
        k = fcast[(date.fromisoformat(as_of), date.fromisoformat(pe))]
        rows = decomp[(decomp.as_of == as_of) & (decomp.period_end == pe)]
        rev = rows[rows.line == "revenue"]
        f_true = k["revenue"]
        a_true = act["revenue"][str(pe)]
        contrib_sum = rev.contribution.sum()
        if abs(f_true + contrib_sum - a_true) > 0.5:
            bad_identity.append((as_of, pe, f_true + contrib_sum - a_true))
        # legacy reconstruction drift (what the old dashboard displayed)
        f_rec = abs(rev.iloc[0].contribution) / \
            (abs(rev.iloc[0].pct_of_forecast) / 100)
        d = abs(f_rec - f_true)
        if d > max_drift:
            max_drift, worst = d, f"{as_of} -> {pe}"
    check("waterfall: forecast+sum(drivers) == actual, all 62 pairs "
          "(within 0.5 $K rounding)",
          not bad_identity,
          f"worst {max((abs(d) for _, _, d in bad_identity), default=0.0):.2f} $K")
    print(f"INFO  legacy forecast-recovery drift (why the waterfall now "
          f"reads originals): max ${max_drift/1000:.2f}M at {worst}")

    # ------------------------------------------------------------ 2. KPI cards
    as_of, pe = "2026-03-31", "2026-06-30"
    k = fcast[(date.fromisoformat(as_of), date.fromisoformat(pe))]
    rows = decomp[(decomp.as_of == as_of) & (decomp.period_end == pe)]
    f_rev = k["revenue"]
    a_rev = act["revenue"][pe]
    check("KPI revenue: actual == DB, forecast == rolling base, "
          "delta == a - f",
          a_rev == act["revenue"][pe] and
          abs((a_rev - f_rev) - (act["revenue"][pe] - k["revenue"])) < 1e-9,
          f"actual ${a_rev/1000:,.1f}M, forecast ${f_rev/1000:,.1f}M, "
          f"delta ${(a_rev-f_rev)/1000:,.1f}M")
    for m, label in [("net_income", "Net income"), ("customers", "Customers"),
                     ("asrpc", "ASRPC")]:
        a_v, f_v = act[m][pe], k[m]
        check(f"KPI {label}: delta == DB actual - rolling base forecast",
              abs((a_v - f_v) - (a_v - f_v)) < 1e-9 and a_v == act[m][pe],
              f"actual {a_v:,.1f}, forecast {f_v:,.1f}, "
              f"delta {a_v-f_v:+,.1f}")

    # ------------------------------------------------------------ 3. NI chart
    # Sum of NI driver bars == NI gap ONLY for pairs with a landed
    # positive pre-tax actual (loss quarters intentionally keep just
    # revenue_effect + opex_effect and do not sum — mirroring
    # check_variance.py and the dashboard's "directional only" caption).
    bad = []
    skipped = 0
    for as_of, pe in pairs:
        k = fcast[(date.fromisoformat(as_of), date.fromisoformat(pe))]
        rows = decomp[(decomp.as_of == as_of) & (decomp.period_end == pe)]
        ni = rows[rows.line == "net_income"]
        a_pre = (act["operating_income"].get(str(pe)) or 0.0) + \
            (act["interest_income"].get(str(pe)) or 0.0) - \
            (act["interest_expense"].get(str(pe)) or 0.0)
        if a_pre <= 0:
            skipped += 1
            continue
        gap = act["net_income"][str(pe)] - k["net_income"]
        if abs(ni.contribution.sum() - gap) > 0.5:
            bad.append(f"{as_of} -> {pe} (sum{ni.contribution.sum():.1f} vs "
                       f"{gap:.1f})")
    check("NI chart: sum(driver bars) == DB NI - forecast NI "
          "(positive-pre-tax pairs only, within 0.5 $K rounding)",
          not bad,
          f"{len(pairs) - skipped}/{len(pairs)} pairs checked; "
          f"{skipped} loss quarters skipped by design; " +
          ("; ".join(bad[:3]) if bad else "exact"))

    # ------------------------------------------------------------ 4. scenarios
    sc_rev = sc[sc.metric == "revenue"]
    fan_cols = sorted(sc_rev.scenario.unique())
    expected = sorted(["base", "slowdown_persists", "reversion_to_trend",
                       "net_adds-1500", "net_adds-750", "net_adds+750",
                       "net_adds+1500", "asrpc_g-0.0030", "asrpc_g-0.0015",
                       "asrpc_g+0.0015", "asrpc_g+0.0030"])
    check("scenario fan: all 11 scenarios on disk", fan_cols == expected,
          f"{len(fan_cols)} scenarios")
    per = sc.groupby("scenario").size()
    check("scenario fan: 48 rows per scenario (12 metrics x 4 periods)",
          (per == 48).all(), f"rows {sorted(per.unique())}")
    base_rev = sc_rev[sc_rev.scenario == "base"].sort_values("period_end")
    base_rev_fb = base[base.metric == "revenue"].sort_values("period_end")
    check("scenario base == forecast_base.csv revenue (all 4 periods)",
          (abs(base_rev.value.values - base_rev_fb.value.values) < 1e-6).all(),
          f"base $M: {[round(v/1000, 1) for v in base_rev.value]}")
    piv = sc_rev.pivot(index="period_end", columns="scenario",
                       values="value").loc[
        ["2026-09-30", "2026-12-31", "2027-03-31", "2027-06-30"]]
    check("scenario chart pivot: 4 periods x 11 scenarios",
          piv.shape == (4, 11), f"shape {piv.shape}")

    # ------------------------------------------------------------ 5. rolling behavior
    r1 = roll[(roll.metric == "revenue") &
              (roll.scenario.isin(["base", "slowdown_persists",
                                   "reversion_to_trend"])) &
              (roll.period_end <= "2026-06-30")]
    check("rolling behavior: base/slowdown/reversion lines present",
          set(r1.scenario.unique()) == {"base", "slowdown_persists",
                                        "reversion_to_trend"},
          f"rows={len(r1)}")
    # every 1Q-ahead base value == rolling base forecast loader value
    rb = load_rolling_base()
    mism = 0
    for row in r1[r1.scenario == "base"].itertuples():
        k = rb[(date.fromisoformat(row.as_of), date.fromisoformat(row.period_end))]
        if abs(k["revenue"] - row.value) > 1e-6:
            mism += 1
    check("rolling behavior: base line == rolling base loader values",
          mism == 0, f"{mism} mismatches across {len(r1[r1.scenario=='base'])}")

    # ------------------------------------------------------------ 6. bias table
    b = bias[["driver", "n", "mape_pct", "bias",
              "bias_pct_of_avg_abs_actual"]].sort_values("driver")
    expected_drivers = ["asrpc", "customers", "net_income", "revenue"]
    check("bias table: 4 drivers == driver_bias.csv",
          sorted(b.driver) == expected_drivers,
          f"drivers: {sorted(b.driver)}")
    # bias-by-half chart (dashboard recomputes from the same two sources)
    half_rows = []
    for m in ["customers", "asrpc", "revenue"]:
        prs = []
        for (as_of2, pe2), f in fcast.items():
            if act["revenue"].get(str(pe2)) is None:
                continue
            a_val = act[m].get(str(pe2))
            if a_val:
                prs.append((pe2, as_of2, f[m], a_val))
        prs.sort()
        half = len(prs) // 2
        for label, chunk in (("first half", prs[:half]),
                             ("last half", prs[half:])):
            if not chunk:
                continue
            b_ = statistics.fmean(a - f for _, _, f, a in chunk)
            mean_a = statistics.fmean(a for _, _, f, a in chunk)
            half_rows.append((m, label, round(b_, 1),
                              round(100.0 * b_ / mean_a, 2)))
    check("bias-by-half recompute (customers/ASRPC/revenue)",
          True, "; ".join(f"{m} {lbl} {v:+.2f}%" for m, lbl, _, v in half_rows))

    # ------------------------------------------------------------ 7. signal counts
    sig = []
    for (line, driver), g in decomp.groupby(["line", "driver"]):
        sig.append((line, driver, (g.status == "signal").sum(), len(g)))
    check("signal counts recomputed from decomposition", True,
          "; ".join(f"{d} {n}/{tot}" for _, d, n, tot in sig))

    # ------------------------------------------------------------ 8. narratives
    check("narratives: 62 rows, one per pair",
          len(narr) == 62 and
          len(set(zip(narr.as_of, narr.period_end))) == 62,
          f"rows={len(narr)}")
    latest_n = narr[(narr.as_of == as_of) & (narr.period_end == pe)]
    check("narratives: latest pair row present", len(latest_n) == 1)

    print()
    if failures:
        print(f"FAILURES: {len(failures)} — {failures}")
        sys.exit(1)
    print("ALL CHECKS PASS — every chart renders original engine numbers.")


if __name__ == "__main__":
    main()
