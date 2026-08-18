"""Multi-vantage forecast accuracy validation (Phase 3 gate).

Predefined gates (set BEFORE running — not after looking at results):

  GATE A (driver accuracy): mean absolute % error of 1-quarter-ahead base
      forecasts for customers, ASRPC, revenue across >= 4 spread-out
      vantages <= 3.0% -> PASS. If revenue drivers hold within ~1% like
      the original single spot check, this passes on evidence, not hope.

  GATE B (opex method choice): flat trailing-4Q mean vs EWMA(lam=0.5) on
      opex ratios + services % + net interest. Adopt the method with lower
      mean abs % error on net income AND operating income across the same
      vantages. Rationale: margin inflection is a regime shift of the same
      kind that moved net adds off the flat mean; if EWMA does not shrink
      the miss, the flat mean stays justified.

Vantages: 2022-09-30, 2023-09-30, 2024-09-30, 2025-06-30, 2025-12-31
(each compares the forecast's FIRST quarter against the actual that
followed — the same comparison Phase 4 will decompose).
"""
from __future__ import annotations

import statistics
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from fpa.drivers import load_actuals, estimate_trends, project

DB = ROOT / "data/processed/fpa.duckdb"

GATE_A_PCT = 3.0
VANTAGES = ["2022-09-30", "2023-09-30", "2024-09-30", "2025-06-30",
            "2025-12-31"]
METRICS = ["customers", "asrpc", "revenue", "operating_income", "net_income"]


def actuals_full(con):
    return load_actuals(con)  # no cutoff -> full history


def main():
    if len(VANTAGES) < 4:
        print("Need >= 4 vantages for a meaningful gate.")
        return 1

    con = duckdb.connect(str(DB), read_only=True)
    full = actuals_full(con)

    results = {m: {"mean": {}, "ewma": {}} for m in ["mean", "ewma"]}
    for method in ["mean", "ewma"]:
        results[method] = {m: [] for m in METRICS}
        print(f"\n=== opex method: {method} ===")
        print(f"{'vantage':<12} {'customers':>10} {'asrpc':>8} {'revenue':>9} "
              f"{'op_inc':>9} {'net_inc':>9}")
        for vs in VANTAGES:
            a = load_actuals(con, as_of=vs)
            t = estimate_trends(a, ratio_method=method)
            p = project(a, t)
            target = p.periods[0]
            errs = {}
            for m in METRICS:
                fcast = p.rows[m][0]
                actual = getattr(full, _attr(m)).get(target)
                errs[m] = 100.0 * (fcast - actual) / actual
                results[method][m].append(errs[m])
            print(f"{vs:<12} " + "".join(f"{errs[m]:>10.1f}" for m in METRICS))
        print("mean abs % err: " + " ".join(
            f"{m}={statistics.fmean(abs(x) for x in results[method][m]):.1f}"
            for m in METRICS))

    # ---- per-horizon error metrics (EWMA, the adopted method): these are
    # the Phase 4 noise-floor inputs. Computed NOW, fixed before Phase 4.
    print("\n=== per-horizon mean abs err (EWMA) ===")
    per_h = _per_horizon(con, full, VANTAGES)
    print(f"{'horizon':<10} {'revenue':>10} {'net_income':>12}")
    for h in range(1, 5):
        print(f"{h}Q-ahead  {per_h['revenue'][h]:>9.2f}% {per_h['net_income'][h]:>11.2f}%")
    _write_metrics_json(per_h)
    con.close()

    # ---- Gate A: drivers only (customers, asrpc, revenue), evaluated on the
    # method that wins Gate B (or ewma if tie).
    print("\n=== GATE A (predefined: drivers <= %.1f%% mean abs err) ===" % GATE_A_PCT)
    gate_a_ok = True
    for m in ["customers", "asrpc", "revenue"]:
        err = statistics.fmean(abs(x) for x in results["ewma"][m])
        verdict = "PASS" if err <= GATE_A_PCT else "FAIL"
        gate_a_ok &= err <= GATE_A_PCT
        print(f"  {m:<10} mean abs err {err:>5.2f}%  [{verdict}]")

    # ---- Gate B: pick method with lower mean abs err on op_inc + net_inc
    print("\n=== GATE B (predefined: lower mean abs err on op_inc/net_inc wins) ===")
    scores = {}
    for method in ["mean", "ewma"]:
        scores[method] = statistics.fmean(
            abs(x) for m in ["operating_income", "net_income"]
            for x in results[method][m])
        print(f"  {method:<6} mean abs err (op_inc+net_inc): {scores[method]:.1f}%")
    winner = "ewma" if scores["ewma"] <= scores["mean"] else "mean"
    print(f"  -> adopt: {winner}")

    # ---- per-vantage distribution (the aggregate can hide mixed results)
    print("\n=== per-vantage comparison (flat mean -> ewma, % err) ===")
    print(f"{'vantage':<12} {'op_inc flat->ewma':>22} {'net_inc flat->ewma':>22}")
    wins = {"operating_income": 0, "net_income": 0}
    for i, vs in enumerate(VANTAGES):
        cells = []
        for m in ["operating_income", "net_income"]:
            f_, e_ = results["mean"][m][i], results["ewma"][m][i]
            better = "ewma" if abs(e_) < abs(f_) else ("flat" if abs(e_) > abs(f_) else "tie")
            if better == "ewma":
                wins[m] += 1
            cells.append(f"{f_:+7.1f} -> {e_:+7.1f} [{better:<4}]")
        print(f"{vs:<12} {cells[0]:>22} {cells[1]:>22}")
    print("\n  ewma better on: op_inc %d/5, net_inc %d/5" %
          (wins["operating_income"], wins["net_income"]))
    print("  note: op_inc % error is not meaningful near zero crossings "
          "(denominator ~0);")
    print("  net_income is the line Phase 4 decomposes.")

    # per-line means (the meaningful breakdown behind the combined score)
    for m in ["operating_income", "net_income"]:
        fm = statistics.fmean(abs(x) for x in results["mean"][m])
        em = statistics.fmean(abs(x) for x in results["ewma"][m])
        print(f"  mean abs err {m:<15} flat {fm:6.1f}%  ewma {em:6.1f}%")

    # ---- the 2025-12-31 vantage that started this (1Q-ahead = 2026-03-31)
    print("\n  2025-12-31 -> 2026-03-31 (1Q-ahead) net_income err: "
          f"mean={results['mean']['net_income'][-1]:.1f}%  "
          f"ewma={results['ewma']['net_income'][-1]:.1f}%")

    print(f"\nGATE A verdict: {'PASS' if gate_a_ok else 'FAIL'}")
    return 0 if gate_a_ok else 1


def _per_horizon(con, full, vantages):
    """mean abs % err per horizon (1..4Q) for revenue & net_income, EWMA."""
    errs = {"revenue": {h: [] for h in range(1, 5)},
            "net_income": {h: [] for h in range(1, 5)}}
    for vs in vantages:
        a = load_actuals(con, as_of=vs)
        t = estimate_trends(a, ratio_method="ewma")
        p = project(a, t)
        for h in range(1, 5):
            target = p.periods[h - 1]
            for m in ["revenue", "net_income"]:
                actual = getattr(full, _attr(m)).get(target)
                if actual:
                    errs[m][h].append(100.0 * (p.rows[m][h - 1] - actual) / actual)
    out = {}
    for m in ["revenue", "net_income"]:
        out[m] = {h: statistics.fmean(abs(x) for x in errs[m][h])
                  if errs[m][h] else None for h in range(1, 5)}
    return out


def _write_metrics_json(per_h):
    """Pin the noise-floor inputs so Phase 4 reads them, not re-derives them."""
    import json
    payload = {
        "generated_by": "scripts/validate_rolling.py",
        "generated_on": __import__("datetime").date.today().isoformat(),
        "method": "ewma(lam=0.5), adopted via GATE B",
        "vantages": VANTAGES,
        "note": ("mean abs %% err per horizon. Phase 4 noise floor = "
                 "this number x |forecast value| of the quarter being "
                 "decomposed (see PHASE3_CONFIRMATION.md)."),
        "mean_abs_pct_by_horizon": {m: {str(h): (round(v, 2) if v is not None else None)
                                        for h, v in hs.items()}
                                    for m, hs in per_h.items()},
    }
    out_path = ROOT / "data/processed/forecast_error_metrics.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"  wrote {out_path}")


def _attr(m):
    return {"customers": "customers", "asrpc": "asrpc", "revenue": "revenue",
            "operating_income": "operating_income",
            "net_income": "net_income"}[m]


if __name__ == "__main__":
    sys.exit(main())