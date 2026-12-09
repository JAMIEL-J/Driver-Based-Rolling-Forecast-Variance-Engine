"""Streamlit dashboard — forecast vs actual, variance waterfall,
scenario comparison, auto-narrative.

Run:  streamlit run src/fpa/dashboard.py   (from project root)

Sections:
  1. Latest quarter  — KPI cards + auto-narrative + revenue waterfall
  2. Forecast vs actual — any vantage's forecast trajectory vs landed actuals
  3. Variance waterfall — per-pair driver decomposition (revenue + NI)
  4. Scenarios — live 2026-Q3..2027-Q2 comparison + rolling behavior
  5. Driver bias & signal — MAPE/bias, half-split, signal counts

Every chart renders numbers straight from the persisted engine artifacts
(DuckDB actuals, rolling_forecasts.csv, variance_decomposition.csv,
driver_bias.csv, forecast_scenarios.csv, narratives.csv) — the dashboard
computes nothing new. scripts/check_dashboard_sources.py re-verifies that
each chart's values match its source files.
"""
from __future__ import annotations

import statistics
import sys
from datetime import date
from pathlib import Path

import json
import duckdb
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from fpa.drivers import load_actuals  # noqa: E402
from fpa.narrative import load_decomp, narrative_for  # noqa: E402
from fpa.variance import load_rolling_base  # noqa: E402

DB = str(ROOT / "data/processed/fpa.duckdb")
ROLLING = ROOT / "data/processed/rolling_forecasts.csv"
DECOMP = ROOT / "data/processed/variance_decomposition.csv"
BIAS = ROOT / "data/processed/driver_bias.csv"
SCEN = ROOT / "data/processed/forecast_scenarios.csv"
NARR = ROOT / "data/processed/narratives.csv"
CF_BRIDGE = ROOT / "data/processed/cash_flow_bridge.csv"
CF_ANALYSIS = ROOT / "data/processed/cash_flow_analysis.json"

st.set_page_config(page_title="HubSpot Rolling Forecast & Variance Engine",
                   page_icon="📊", layout="wide")

# ---------------------------------------------------------------- palette
# The app is locked to the light theme (.streamlit/config.toml), so chart
# colors are the light-mode palette, period. No theme-detection needed.
ACCENT = "#1e3a8a"      # forecast / base
POS = "#16a34a"         # favourable movement
NEG = "#dc2626"         # unfavourable movement
GRAY = "#94a3b8"        # history / noise / bands
GRID = "#e2e8f0"


def palette() -> dict:
    """Light-theme chart colors (the app is locked to light mode)."""
    return {"accent": ACCENT, "pos": POS, "neg": NEG, "gray": GRAY,
            "grid": GRID, "text": "#1e293b", "band": "#cbd5e1",
            "hover_bg": "white", "hover_fg": "#1e293b"}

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

SCEN_LABEL = {
    "base": "Base",
    "slowdown_persists": "Slowdown persists",
    "reversion_to_trend": "Reversion to trend",
    "asrpc_g+0.0015": "ASRPC growth +0.15pp",
    "asrpc_g+0.0030": "ASRPC growth +0.30pp",
    "asrpc_g-0.0015": "ASRPC growth −0.15pp",
    "asrpc_g-0.0030": "ASRPC growth −0.30pp",
    "net_adds+750": "Net adds +750",
    "net_adds+1500": "Net adds +1,500",
    "net_adds-750": "Net adds −750",
    "net_adds-1500": "Net adds −1,500",
}


# ---------------------------------------------------------------- loaders
@st.cache_data
def load_actuals_plain() -> dict:
    con = duckdb.connect(DB, read_only=True)
    a = load_actuals(con)
    con.close()
    # ISO-string keys so they match the CSV-derived keys everywhere
    return {m: {str(k): v for k, v in getattr(a, m).items()} for m in
            ["customers", "asrpc", "revenue", "net_income", "sub_rev",
             "services_rev", "operating_income"]}


@st.cache_data
def load_rolling() -> pd.DataFrame:
    return pd.read_csv(ROLLING)


@st.cache_data
def load_decomp_df() -> pd.DataFrame:
    return pd.read_csv(DECOMP)


@st.cache_data
def load_bias() -> pd.DataFrame:
    return pd.read_csv(BIAS)


@st.cache_data
def load_scenarios() -> pd.DataFrame:
    return pd.read_csv(SCEN)


@st.cache_data
def load_narratives() -> pd.DataFrame:
    return pd.read_csv(NARR)


@st.cache_data
def load_cf_bridge() -> pd.DataFrame:
    return pd.read_csv(CF_BRIDGE)


@st.cache_data
def load_cf_analysis() -> dict:
    return json.loads(CF_ANALYSIS.read_text(encoding="utf-8"))


@st.cache_data
def load_rolling_base_cached() -> dict:
    return load_rolling_base()


# ---------------------------------------------------------------- helpers
def fmt_m(k: float) -> str:
    """$M with the sign BEFORE the dollar sign, so Streamlit's metric
    delta coloring (and readers) see the sign correctly."""
    s = f"{k / 1000:,.1f}"
    return (s[0] + "$" + s[1:] + "M") if s[0] in "+-" else "$" + s + "M"


def fmt_delta_dollar(v: float) -> str:
    """Signed plain-dollar delta, sign first (e.g. -$100, +$50)."""
    s = f"{v:+,.0f}"
    return (s[0] + "$" + s[1:]) if s[0] in "+-" else "$" + s


def pairs_with_actual(decomp: pd.DataFrame) -> list:
    vals = decomp[["as_of", "period_end"]].drop_duplicates().values
    return sorted((str(a), str(p)) for a, p in vals)


def style_fig(fig: go.Figure, height: int, title: str) -> go.Figure:
    p = palette()
    fig.update_layout(title=title, height=height, margin=dict(t=60, b=20),
                      paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(size=13, color=p["text"]),
                      hovermode="closest",
                      hoverlabel=dict(bgcolor=p["hover_bg"],
                                      font_size=12, font_color=p["hover_fg"],
                                      bordercolor=p["grid"]),
                      modebar=dict(color=p["gray"], activecolor=p["text"],
                                   bgcolor="rgba(0,0,0,0)"))
    fig.update_yaxes(gridcolor=p["grid"], zerolinecolor=p["grid"],
                     tickfont=dict(color=p["text"]))
    fig.update_xaxes(gridcolor=p["grid"], tickfont=dict(color=p["text"]))
    fig.update_layout(legend=dict(font=dict(color=p["text"])))
    return fig


def revenue_waterfall(rows: pd.DataFrame, f_forecast: float,
                      f_actual: float) -> go.Figure:
    """Forecast -> drivers -> actual waterfall for one pair ($M).

    The Forecast and Actual bars are the ORIGINAL numbers — the rolling
    base forecast and the landed actual — never recovered from the
    rounded pct_of_forecast column (that reconstruction drifts by up to
    several $M on large forecasts).
    """
    rev = rows[rows.line == "revenue"].sort_values("driver")
    order = ["volume", "price", "mix", "residual"]
    rev = rev.set_index("driver").loc[order]
    p = palette()
    fig = go.Figure(go.Waterfall(
        x=["Forecast"] + [DRIVER_LABEL[d] for d in order] + ["Actual"],
        measure=["absolute"] + ["relative"] * 4 + ["total"],
        y=[f_forecast / 1000] + [c / 1000 for c in rev.contribution]
          + [f_actual / 1000],
        connector={"line": {"color": p["gray"]}},
        increasing={"marker": {"color": p["pos"]}},
        decreasing={"marker": {"color": p["neg"]}},
        totals={"marker": {"color": p["accent"]}},
        text=[fmt_m(v) for v in [f_forecast] + list(rev.contribution)
              + [f_actual]],
        textposition="outside",
    ))
    return style_fig(fig, 420, "Revenue gap by driver ($M)")


def ni_chart(rows: pd.DataFrame) -> go.Figure:
    ni = rows[rows.line == "net_income"]
    p = palette()
    fig = go.Figure(go.Bar(
        x=[DRIVER_LABEL[r.driver] for r in ni.itertuples()],
        y=[c / 1000 for c in ni.contribution],
        marker_color=[p["pos"] if c >= 0 else p["neg"]
                      for c in ni.contribution],
        text=[fmt_m(c) for c in ni.contribution], textposition="outside",
    ))
    return style_fig(fig, 380,
                     "Net income gap by driver — directional only ($M)")


def signal_table(decomp: pd.DataFrame) -> pd.DataFrame:
    out = []
    for (line, driver), g in decomp.groupby(["line", "driver"]):
        sig = g[g.status == "signal"]
        out.append({
            "line": line, "driver": DRIVER_LABEL.get(driver, driver),
            "signal_quarters": len(sig), "n": len(g),
            "mean_abs_all_$M": g.contribution.abs().mean() / 1000,
            "mean_abs_signal_$M": sig.contribution.abs().mean() / 1000
            if len(sig) else 0.0,
        })
    return pd.DataFrame(out)


def bias_by_half() -> pd.DataFrame:
    """Signed bias, first vs last half of the sample."""
    fcast = load_rolling_base_cached()
    act = load_actuals_plain()
    out = []
    for m in ["customers", "asrpc", "revenue"]:
        pairs = []
        for (as_of, pe), f in fcast.items():
            if act["revenue"].get(str(pe)) is None:
                continue
            a_val = act[m].get(str(pe))
            if a_val:
                pairs.append((pe, as_of, f[m], a_val))
        pairs.sort()  # chronological by period end, ties by vantage
        half = len(pairs) // 2
        for label, chunk in (("first half", pairs[:half]),
                             ("last half", pairs[half:])):
            if not chunk:
                continue
            bias = statistics.fmean(a - f for _, _, f, a in chunk)
            mean_a = statistics.fmean(a for _, _, f, a in chunk)
            out.append({"driver": m, "half": label,
                        "bias_$K": round(bias, 1),
                        "bias_pct": round(100.0 * bias / mean_a, 2)})
    return pd.DataFrame(out)


# ---------------------------------------------------------------- app
st.title("HubSpot — Driver-Based Rolling Forecast & Variance Engine")

decomp = load_decomp_df()
pairs = pairs_with_actual(decomp)
latest = pairs[-1]
vantages = sorted(set(a for (a, _pe) in load_rolling_base_cached()))
st.caption(f"Rolling forecast engine · {len(vantages)} forecast dates · "
           f"{len(pairs)} forecast-vs-actual comparisons · data through {latest[1]}")

st.caption("Project question: which revenue driver carries the highest "
           "forecast risk into 2026-Q3 → 2027-Q2? "
           "**Answer (noise-floor rules applied): ASRPC (price)** — "
           r"37/62 quarters above the pinned floor, mean abs \$24.5M/quarter "
           "when signal; customer volume 1/62, services mix 0/62. "
           "Net income is an opex story, not a revenue story (directional "
           "only).")

tabs = st.tabs(["Latest quarter", "Forecast vs actual", "Variance waterfall",
                "Scenarios", "Driver bias & signal", "Cash Flow Bridge"])

with tabs[0]:
    as_of, pe = latest
    act = load_actuals_plain()
    rows = decomp[(decomp.as_of == as_of) & (decomp.period_end == pe)]
    fcast_vals = load_rolling_base_cached().get(
        (date.fromisoformat(as_of), date.fromisoformat(pe)), {})
    f_rev = fcast_vals.get("revenue", 0.0)
    a_rev = act["revenue"][pe]

    st.subheader(f"Latest quarter — actual {pe} vs forecast made {as_of}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Revenue (actual)", fmt_m(a_rev),
              f"{fmt_m(a_rev - f_rev)} vs forecast",
              help="Actual revenue vs the base-scenario forecast of this "
                   "vintage")
    c2.metric("Net income (actual)", fmt_m(act["net_income"][pe]),
              f"{fmt_m(act['net_income'][pe] - fcast_vals.get('net_income', 0))} vs forecast",
              help="Directional only — the net-income forecast error is "
                   "large relative to the gap")
    c3.metric("Customers (actual)", f"{act['customers'][pe]:,}",
              f"{act['customers'][pe] - fcast_vals.get('customers', 0):+,} vs forecast",
              help="Customer count at quarter end")
    c4.metric("ASRPC (actual)", f"${act['asrpc'][pe]:,.0f}",
              f"{fmt_delta_dollar(act['asrpc'][pe] - fcast_vals.get('asrpc', 0))} vs forecast",
              help="Average subscription revenue per customer, annualized")

    st.info(f"**What happened — forecast made {as_of} vs actual {pe}:**\n\n"
            f"{narrative_for(as_of, pe).replace('$', '\\$')}")

    st.plotly_chart(revenue_waterfall(rows, f_rev, a_rev),
                    width="stretch", key="w_latest")
    st.caption("How to read: start at the left bar (Forecast). Each colored "
               "bar shows how much one driver moved revenue toward the "
               "actual — green = helped, red = hurt. The right bar is the "
               "actual revenue, in $M.")

    st.plotly_chart(ni_chart(rows), width="stretch", key="ni_latest")
    st.caption("Net income is shown for direction only — how much each "
               "driver helped or hurt, not a precise split. In loss "
               "quarters the tax effect cannot be separated, so only two "
               "bars appear.")

with tabs[1]:
    st.subheader("Forecast vs actual by period")
    col_a, col_b = st.columns(2)
    with col_a:
        as_of = st.selectbox("Forecast vintage (as-of)", vantages,
                             index=len(vantages) - 2, key="fv")
    with col_b:
        metric = st.selectbox("Metric", ["revenue", "customers", "asrpc",
                                         "net_income"], key="fm")
    fcast = load_rolling_base_cached()
    periods = sorted(pe for (a, pe) in fcast if a == as_of)
    f_vals = [fcast[(as_of, pe)][metric] for pe in periods]
    a_vals = [act[metric].get(str(pe)) for pe in periods]
    p = palette()
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=periods, y=f_vals, mode="lines+markers",
                             name=f"Forecast (as of {as_of})",
                             line=dict(color=p["accent"], width=3),
                             marker=dict(size=7),
                             customdata=[v / 1000 for v in f_vals],
                             hovertemplate="<b>%{fullData.name}</b><br>%{x}"
                                           "<br>$%{customdata:,.1f}M"
                                           "<extra></extra>"))
    fig.add_trace(go.Scatter(x=periods, y=a_vals, mode="markers",
                             name="Actual (landed)", marker=dict(size=12,
                             color=p["pos"]),
                             customdata=[v / 1000 if v else None
                                         for v in a_vals],
                             hovertemplate="<b>Actual (landed)</b><br>%{x}"
                                           "<br>$%{customdata:,.1f}M"
                                           "<extra></extra>"))
    hist = [(pe, v) for pe, v in act[metric].items()
            if v is not None and pe <= str(periods[0])]
    fig.add_trace(go.Scatter(x=[p for p, _ in hist], y=[v for _, v in hist],
                             mode="lines", name="History",
                             line=dict(color=p["gray"], dash="dot")))
    st.plotly_chart(style_fig(fig, 460,
                              f"{metric} — forecast vs actual ($K)"),
                    width="stretch", key="fv_chart")
    st.caption("Blue line = the forecast made on the selected date. Green "
               "dots = actual results that later landed. Dotted line = "
               "history before the forecast.")

with tabs[2]:
    st.subheader("Variance waterfall by driver")
    sel = st.selectbox("Pair (forecast vintage → actual quarter)", pairs,
                       index=len(pairs) - 1, key="vw")
    as_of, pe = sel
    rows = decomp[(decomp.as_of == as_of) & (decomp.period_end == pe)]
    fcast_vals = load_rolling_base_cached().get(
        (date.fromisoformat(as_of), date.fromisoformat(pe)), {})
    f_rev = fcast_vals.get("revenue", 0.0)
    a_rev = act["revenue"].get(pe)

    st.info(f"**What happened — forecast made {as_of} vs actual {pe}:**\n\n"
            f"{narrative_for(as_of, pe).replace('$', '\\$')}")

    st.plotly_chart(revenue_waterfall(rows, f_rev, a_rev),
                    width="stretch", key="w_sel")
    st.caption("How to read: start at the left bar (Forecast). Each colored "
               "bar shows how much one driver moved revenue toward the "
               "actual — green = helped, red = hurt. The right bar is the "
               "actual revenue, in $M.")

    st.plotly_chart(ni_chart(rows), width="stretch", key="ni_sel")
    st.caption("Net income is shown for direction only — how much each "
               "driver helped or hurt, not a precise split. In loss "
               "quarters the tax effect cannot be separated, so only two "
               "bars appear.")

    show = rows[["line", "driver", "contribution", "pct_of_forecast",
                 "floor", "status"]].copy()
    show["driver"] = show.driver.map(DRIVER_LABEL)
    show["contribution"] = (show.contribution / 1000).round(1)
    show["pct_of_forecast"] = show.pct_of_forecast.round(2)
    show["floor"] = (show.floor / 1000).round(1)
    show.columns = ["line", "driver", "contribution $M", "% of forecast",
                    "floor $M", "status"]
    st.dataframe(show, width="stretch", hide_index=True)
    st.caption("signal = the driver's effect is bigger than the model's "
               "own measured error rate, so it can be ranked. noise = too "
               "small to trust, shown for information only. Net income is "
               "direction only.")

with tabs[3]:
    st.subheader("Scenario comparison — live forecast (2026-Q3 → 2027-Q2)")
    sc = load_scenarios()
    sc = sc[sc.metric == "revenue"]
    piv = sc.pivot(index="period_end", columns="scenario", values="value")
    piv = piv.loc[["2026-09-30", "2026-12-31", "2027-03-31", "2027-06-30"]]
    fig = go.Figure()
    named = ["slowdown_persists", "reversion_to_trend"]
    p = palette()
    for col in piv.columns:
        label = SCEN_LABEL.get(col, col)
        if col == "base":
            fig.add_trace(go.Scatter(x=piv.index, y=piv[col],
                                     mode="lines+markers", name=label,
                                     line=dict(color=p["accent"], width=4),
                                     marker=dict(size=8),
                                     customdata=piv[col] / 1000,
                                     hovertemplate="<b>%{fullData.name}"
                                                   "</b><br>%{x}<br>"
                                                   "$%{customdata:,.1f}M"
                                                   "<extra></extra>"))
        elif col in named:
            fig.add_trace(go.Scatter(x=piv.index, y=piv[col],
                                     mode="lines+markers", name=label,
                                     line=dict(width=2.5), marker=dict(size=6),
                                     customdata=piv[col] / 1000,
                                     hovertemplate="<b>%{fullData.name}"
                                                   "</b><br>%{x}<br>"
                                                   "$%{customdata:,.1f}M"
                                                   "<extra></extra>"))
        else:
            fig.add_trace(go.Scatter(x=piv.index, y=piv[col],
                                     mode="lines+markers", name=label,
                                     line=dict(color=p["band"], width=1),
                                     marker=dict(size=4),
                                     customdata=piv[col] / 1000,
                                     hovertemplate="<b>%{fullData.name}"
                                                   "</b><br>%{x}<br>"
                                                   "$%{customdata:,.1f}M"
                                                   "<extra></extra>"))
    st.plotly_chart(style_fig(fig, 460, "Revenue by scenario ($K)"),
                    width="stretch", key="scen_chart")
    st.caption("Bold blue line = base forecast. Thin gray lines = what-if "
               "shifts in customer growth or pricing. Colored lines = "
               "named scenarios (slowdown persists, reversion to trend).")

    st.subheader("Rolling behavior — 1Q-ahead revenue across vantages")
    roll = load_rolling()
    r1 = roll[(roll.metric == "revenue") & (roll.scenario.isin(
        ["base", "slowdown_persists", "reversion_to_trend"]))]
    # 1Q-ahead only: for each target quarter, the forecast made by the
    # immediately preceding vantage (the latest as_of for that period).
    r1 = (r1.sort_values("as_of")
          .groupby(["scenario", "period_end"], as_index=False).tail(1))
    r1 = r1[r1.period_end <= "2026-06-30"]
    p = palette()
    fig2 = go.Figure()
    scn_colors = {"base": p["accent"], "slowdown_persists": "#f59e0b",
                  "reversion_to_trend": "#8b5cf6"}
    for scn in ["base", "slowdown_persists", "reversion_to_trend"]:
        d = r1[r1.scenario == scn]
        fig2.add_trace(go.Scatter(x=d.period_end, y=d.value,
                                  mode="lines+markers",
                                  name=SCEN_LABEL[scn],
                                  line=dict(color=scn_colors[scn], width=2.5),
                                  marker=dict(size=6),
                                  customdata=d.value / 1000,
                                  hovertemplate="<b>%{fullData.name}"
                                                "</b><br>%{x}<br>"
                                                "$%{customdata:,.1f}M"
                                                "<extra></extra>"))
    hist = [(pe, v) for pe, v in act["revenue"].items()
            if v is not None and pe <= "2026-06-30"]
    fig2.add_trace(go.Scatter(x=[p for p, _ in hist], y=[v for _, v in hist],
                              mode="lines+markers", name="Actual",
                              line=dict(color=p["pos"], width=3),
                              marker=dict(size=7),
                              customdata=[v / 1000 for _, v in hist],
                              hovertemplate="<b>Actual</b><br>%{x}<br>"
                                            "$%{customdata:,.1f}M"
                                            "<extra></extra>"))
    st.plotly_chart(style_fig(fig2, 420,
                              "1Q-ahead revenue forecast vs actual, every "
                              "vantage ($K)"),
                    width="stretch", key="roll_chart")
    st.caption("For each quarter, the forecast made one quarter earlier "
               "vs what actually landed — the engine's track record.")

with tabs[4]:
    st.subheader("Forecast accuracy & systematic bias")
    st.markdown("**Per-driver MAPE + signed bias (62 quarters)**")
    b = load_bias().copy()
    b["bias_$K"] = b.bias.round(0)
    b["mape_pct"] = b.mape_pct.round(2)
    b["bias_pct_of_avg_abs_actual"] = \
        b.bias_pct_of_avg_abs_actual.round(2)
    st.dataframe(b[["driver", "n", "mape_pct", "bias_$K",
                    "bias_pct_of_avg_abs_actual"]],
                 width="stretch", hide_index=True)
    st.caption("MAPE = average forecast error as a % of actual revenue. "
               "Bias = average miss (actual − forecast); + means we "
               "under-forecast, − means we over-forecast.")

    st.markdown("**Bias by sample half — persistent or fading?**")
    bh = bias_by_half()
    p = palette()
    fig = go.Figure(go.Bar(
        x=bh.driver + " (" + bh.half + ")",
        y=bh.bias_pct,
        marker_color=[p["gray"], p["accent"]] * 3,
        text=[f"{v:+.2f}%" for v in bh.bias_pct],
        textposition="outside"))
    st.plotly_chart(style_fig(fig, 380,
                              "Signed bias, % of avg actual"),
                    width="stretch", key="bias_chart")
    st.caption("First vs last half of the sample — is the bias persistent "
               "or fading? Early on, customer forecasts ran low while "
               "ASRPC ran high (the errors offset); both converged in the "
               "last half.")

    st.markdown("**Signal counts per driver (pinned noise floor)**")
    st.dataframe(signal_table(decomp), width="stretch", hide_index=True)
    st.caption("signal = the driver moved revenue more than the model's "
               "own error rate, so it can be ranked. n = number of "
               "quarters with actual results.")

with st.expander("Method & gates — the discipline behind these numbers"):
    st.markdown(r"""
- **Driver identity (validated):** sub_rev = ASRPC × avg customers / 4000 —
  mean abs err 0.13%, max 0.54% (n=29).
- **Noise floor (pinned 2026-08-18, before the variance analysis was
  built):** revenue 1.23/1.19/2.15/2.89%, net income 65.73/122.87/76.56/
  334.09% (1Q–4Q-ahead, EWMA method, 5 spread-out vantages). floor =
  E × |forecast|; below floor = noise (reported, not ranked);
  |c1−c2| < 0.5×floor = tied. Conclusion robust to floor 0.5×–2× (price
  dominant at every multiplier).
- **Decomposition:** textbook (volume at forecast price, price at actual
  volume); interaction term mean \$87K/q — ranking identical under all
  three conventions. Reconciliation exact (\$0.00 revenue, \$0.07 NI).
- **Net income:** directional only — no % attribution, no ranking.
- **Revenue band on 2026-Q3 (\$934.3M–\$957.6M):** heuristic range (mean
  abs err ±1.23%), NOT a confidence interval; asymmetric risk via ASRPC.
- **Tax:** median of last 4 positive-pre-tax quarters ±10pp outlier rule →
  17.2% (THIN, 3 effective points); 21% fallback pre-profitability.
- **Opex:** EWMA(λ=0.5) adopted via a predefined method gate; flat-mean
  retained as code path.
""")

with tabs[5]:
    cf_df = load_cf_bridge()
    cf_meta = load_cf_analysis()
    st.subheader("Cash Flow Bridge — Net Income to Operating & Free Cash Flow")
    st.caption(
        "Historical GAAP cash flow reconciliation (2019-Q1 → 2026-Q3). "
        "FCF (SaaS) = Operating Cash Flow − PP&E CapEx − Capitalized Software."
    )

    cf_periods = cf_df["period_end"].tolist()
    sel_cf_period = st.selectbox(
        "Select quarter",
        options=list(reversed(cf_periods)),
        index=0,
        key="cf_period_select",
    )
    row = cf_df[cf_df["period_end"] == sel_cf_period].iloc[0]

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Net Income", f"${row['net_income'] / 1000:.1f}M")
    c2.metric("Operating Cash Flow", f"${row['op_cash_flow'] / 1000:.1f}M")
    c3.metric("Free Cash Flow (SaaS)", f"${row['fcf_saas'] / 1000:.1f}M")
    c4.metric("NI → OCF Gap", f"${row['ni_to_ocf_gap'] / 1000:+.1f}M")
    c5.metric("FCF Margin", f"{row['fcf_margin_pct']:.1f}%")

    wf_labels = [
        "Net Income", "SBC", "D&A", "Other Non-Cash",
        "Deferred Rev", "Other WC", "Operating CF",
        "CapEx (PP&E+SW)", "Free Cash Flow",
    ]
    wf_values = [
        row["net_income"] / 1000.0,
        row["sbc"] / 1000.0,
        row["da"] / 1000.0,
        row["other_non_cash"] / 1000.0,
        row["def_rev_change"] / 1000.0,
        row["other_wc_change"] / 1000.0,
        0.0,
        -row["capex_total"] / 1000.0,
        0.0,
    ]
    wf_measures = [
        "absolute", "relative", "relative", "relative",
        "relative", "relative", "total", "relative", "total",
    ]
    fig_cf_wf = go.Figure(
        go.Waterfall(
            x=wf_labels,
            y=wf_values,
            measure=wf_measures,
            text=[
                f"${v:+.1f}M" if m == "relative" else f"${(row['net_income'] if i == 0 else (row['op_cash_flow'] if i == 6 else row['fcf_saas'])) / 1000:.1f}M"
                for i, (v, m) in enumerate(zip(wf_values, wf_measures))
            ],
            textposition="outside",
            increasing={"marker": {"color": "#16a34a"}},
            decreasing={"marker": {"color": "#dc2626"}},
            totals={"marker": {"color": "#1d4ed8"}},
        )
    )
    fig_cf_wf.update_layout(
        title=f"Quarterly Cash Flow Bridge — {sel_cf_period} ($M)",
        yaxis_title="$M",
        height=430,
        margin=dict(t=50, b=40, l=40, r=20),
    )
    st.plotly_chart(fig_cf_wf, width="stretch", key="cf_waterfall")
    st.caption(
        "How to read: Starts at GAAP Net Income, adds non-cash charges (SBC, D&A, other) "
        "and working capital changes (deferred revenue shown separately) to reach Operating Cash Flow, "
        "then deducts PP&E and capitalized software to arrive at Free Cash Flow."
    )

    fig_cf_trend = go.Figure()
    for col_name, label, color in [
        ("net_income", "Net Income ($M)", "#64748b"),
        ("op_cash_flow", "Operating Cash Flow ($M)", "#1d4ed8"),
        ("fcf_saas", "Free Cash Flow SaaS ($M)", "#16a34a"),
    ]:
        fig_cf_trend.add_trace(
            go.Scatter(
                x=cf_df["period_end"],
                y=cf_df[col_name] / 1000.0,
                mode="lines+markers",
                name=label,
                line=dict(color=color, width=2.5),
            )
        )
    fig_cf_trend.update_layout(
        title="Net Income vs Operating Cash Flow vs Free Cash Flow (2019-Q1 → 2026-Q3)",
        yaxis_title="$M",
        height=400,
        margin=dict(t=50, b=40, l=40, r=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
    )
    st.plotly_chart(fig_cf_trend, width="stretch", key="cf_trend")
    st.caption(
        "How to read: Tracks the widening cash conversion gap — SBC and Q4 deferred revenue inflows "
        "consistently keep Operating and Free Cash Flow well above GAAP Net Income."
    )

    st.markdown("**Cumulative NI-to-OCF Gap Decomposition (31 quarters)**")
    st.dataframe(pd.DataFrame(cf_meta.get("gap_ranking", [])), use_container_width=True, hide_index=True)
