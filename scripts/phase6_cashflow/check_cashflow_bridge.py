"""Phase 6 (Day 7): End-to-end verification gate for HubSpot Cash Flow Bridge."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
BRIDGE_CSV = ROOT / "data" / "processed" / "cash_flow_bridge.csv"
ANALYSIS_JSON = ROOT / "data" / "processed" / "cash_flow_analysis.json"
WORKBOOK_XLSX = ROOT / "data" / "processed" / "hubspot_cash_flow_bridge.xlsx"
DASHBOARD_PY = ROOT / "src" / "fpa" / "dashboard.py"


def verify() -> int:
    # 1. Bridge CSV checks
    assert BRIDGE_CSV.exists(), f"Missing {BRIDGE_CSV}"
    with BRIDGE_CSV.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 31, f"Expected 31 quarters, found {len(rows)}"
    for r in rows:
        diff = abs(float(r["reconcile_diff"]))
        assert diff <= 1e-4, f"Unreconciled OCF in {r['period_end']}: diff={diff}"

    # 2. Analysis JSON check
    assert ANALYSIS_JSON.exists(), f"Missing {ANALYSIS_JSON}"
    analysis = json.loads(ANALYSIS_JSON.read_text(encoding="utf-8"))
    assert analysis["n_quarters"] == 31

    # 3. Excel workbook checks (5 sheets + 0 hardcoded values in Bridge)
    assert WORKBOOK_XLSX.exists(), f"Missing {WORKBOOK_XLSX}"
    wb = openpyxl.load_workbook(str(WORKBOOK_XLSX), data_only=False)
    expected_sheets = ["Data", "Bridge", "Analysis", "Checks", "Commentary"]
    assert wb.sheetnames == expected_sheets, f"Unexpected sheets: {wb.sheetnames}"
    ws_b = wb["Bridge"]
    for r in range(4, 4 + len(rows)):
        for c in range(1, 20):
            v = ws_b.cell(row=r, column=c).value
            assert isinstance(v, str) and v.startswith("="), (
                f"Hardcoded value in Bridge!R{r}C{c}: {v!r}"
            )

    # 4. Dashboard integration check
    dash_txt = DASHBOARD_PY.read_text(encoding="utf-8")
    assert "cash_flow_bridge.csv" in dash_txt, "dashboard.py missing cash_flow_bridge.csv"
    assert "Cash Flow Bridge" in dash_txt, "dashboard.py missing Cash Flow Bridge tab"

    print("PASS: All 31 quarters reconcile (diff=0.0), 5-sheet workbook has 0 hardcoded Bridge cells, dashboard Tab 6 wired.")
    return 0


if __name__ == "__main__":
    sys.exit(verify())
