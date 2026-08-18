"""Auto-generated plain-English narrative per period
('why we missed/beat, which driver caused it').

This is the headless, testable core of the dashboard narrative — the
Streamlit app calls `narrative_for()`, and the CLI writes one narrative
per decomposable (as_of, period_end) pair to
data/processed/narratives.csv.

Narrative rules (inherit the pinned noise-floor discipline):
- Drivers above the noise floor are named and ranked by |contribution|.
- Statistically tied (|c1 - c2| < 0.5 x floor) -> listed, not ranked.
- Drivers below the floor are reported with sign and magnitude, marked
  "not rankable" — the miss is indistinguishable from noise at the
  model's own measured error rate.
- Net income is directional only (noise floor rule 4): sign, ordering,
  rough magnitude; no % attribution of the gap.
- Loss quarters (actual pre-tax <= 0): no tax split, stated as such.
"""
from __future__ import annotations

import csv
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DECOMP = ROOT / "data/processed/variance_decomposition.csv"
OUT = ROOT / "data/processed/narratives.csv"

DRIVER_LABEL = {
    "volume": "customer volume",
    "price": "ASRPC (pricing/expansion)",
    "mix": "services mix",
    "residual": "residual (rounding)",
    "revenue_effect": "revenue accuracy",
    "opex_effect": "margin timing (opex ratios)",
    "interest_effect": "net interest",
    "tax_effect": "tax rate",
}


def load_decomp() -> dict:
    """(as_of, period_end) -> {'revenue': [rows], 'net_income': [rows]}."""
    out = {}
    with open(DECOMP, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            r["contribution"] = float(r["contribution"])
            r["pct_of_forecast"] = float(r["pct_of_forecast"])
            r["floor"] = float(r["floor"])
            key = (r["as_of"], r["period_end"])
            out.setdefault(key, {}).setdefault(r["line"], []).append(r)
    return out


def fmt_m(k: float) -> str:
    """$K -> $X.XM (negative included)."""
    return f"${k / 1000:,.1f}M"


def above_floor(rows) -> list:
    return [r for r in rows if r["status"] == "signal"]


def gap_phrase(gap: float) -> str:
    """'beat forecast by $X (+Y%)' / 'missed forecast by $X (Y%)'."""
    if gap >= 0:
        return f"beat forecast by {fmt_m(gap)}"
    return f"missed forecast by {fmt_m(-gap)}"


def revenue_part(rows) -> str:
    """Which revenue driver caused the miss — named, ranked, floored."""
    sig = above_floor(rows)
    if not sig:
        total_below = sum(abs(r["contribution"]) for r in rows)
        floor = max(r["floor"] for r in rows)
        return (f"No revenue driver cleared the noise floor "
                f"(\u00b1{fmt_m(floor)}) — the miss is indistinguishable "
                f"from noise at the model's own error rate (below-floor "
                f"movement totaled {fmt_m(total_below)})")
    sig.sort(key=lambda r: abs(r["contribution"]), reverse=True)
    parts = [f"{DRIVER_LABEL[r['driver']]} {r['contribution'] / 1000:+,.1f}M"
             f" ({r['pct_of_forecast']:+.2f}%)" for r in sig]
    tie = (len(sig) >= 2 and abs(sig[0]["contribution"] - sig[1]["contribution"])
           < 0.5 * min(r["floor"] for r in sig[:2]))
    body = ("statistically tied (within 0.5x the noise floor), not ranked: "
            + "; ".join(parts) if tie
            else "ranked: " + "; ".join(parts))
    below = [r for r in rows if r["status"] == "noise"]
    if below:
        bl = ", ".join(f"{DRIVER_LABEL[r['driver']]} "
                       f"{r['contribution'] / 1000:+,.1f}M" for r in below)
        body += f"; below-floor drivers not rankable ({bl})"
    return body


def ni_part(rows) -> str:
    """Directional-only net income attribution."""
    note = next((r["note"] for r in rows if r.get("note")
                 and "loss quarter" in r["note"]), "")
    if note:
        body = "Actual pre-tax <= 0 (loss quarter) — no tax split; "
    else:
        body = ""
    sig = above_floor(rows)
    if not sig:
        return body + ("directional only: no net-income driver cleared the "
                       "noise floor (net-income forecast error is 65.7% at "
                       "1Q-ahead — the gap is inside the model's own noise)")
    sig.sort(key=lambda r: abs(r["contribution"]), reverse=True)
    parts = "; ".join(f"{DRIVER_LABEL[r['driver']]} "
                      f"{r['contribution'] / 1000:+,.1f}M" for r in sig)
    return body + f"directional only (no % attribution): {parts}"


def narrative_for(as_of: str, period_end: str, decomp=None) -> str:
    if decomp is None:
        decomp = load_decomp()
    key = (as_of, period_end)
    if key not in decomp:
        return (f"No decomposition available for {as_of} -> {period_end} "
                f"(actual may not have landed).")
    lines = decomp[key]
    rev = lines.get("revenue", [])
    ni = lines.get("net_income", [])
    rev_gap = sum(r["contribution"] for r in rev)
    # forecast revenue recovered from any driver row: pct = 100*c/forecast
    f_rev = abs(rev[0]["contribution"]) / (abs(rev[0]["pct_of_forecast"]) / 100)
    pct = 100.0 * rev_gap / f_rev if f_rev else 0.0
    ni_gap = sum(r["contribution"] for r in ni)

    s = (f"{period_end}: revenue {gap_phrase(rev_gap)} ({pct:+.2f}%). "
         f"{revenue_part(rev)}. "
         f"Net income {gap_phrase(ni_gap)}. {ni_part(ni)}.")
    return s


def main():
    decomp = load_decomp()
    rows = []
    for key in sorted(decomp):
        rows.append({"as_of": key[0], "period_end": key[1],
                     "narrative": narrative_for(key[0], key[1], decomp)})
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["as_of", "period_end", "narrative"])
        w.writeheader()
        w.writerows(rows)
    print(f"Saved {len(rows)} narratives -> {OUT}")
    print("\n--- sample: latest landed pair ---")
    print(rows[-1]["narrative"])
    print("\n--- sample: a no-signal quarter ---")
    for r in rows:
        if "indistinguishable from noise" in r["narrative"]:
            print(r["narrative"])
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())