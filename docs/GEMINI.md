# Project Context — Driver-Based Rolling Forecast & Variance Engine

This file is context for any AI coding agent (Gemini CLI, Claude Code, etc.) working in this repo. Read this before writing any code. The full locked plan is in `fpa-rolling-forecast-project-plan.md` in this same directory — read that too, it's the source of truth.

All project-specific facts (company, business question, data-source rules, phase order) live here and only here. The calculation methodology (how to actually compute variance decomposition, churn estimates, forecast accuracy, etc.) lives in the separate `fpa-analysis-techniques` skill — apply that skill's formulas to the project facts below, don't duplicate the math here and don't duplicate project facts there.

## What this project is
An FP&A-style rolling forecast tool built on real HubSpot Inc. (CIK 1404655) public filings. It is NOT a static 3-statement model — the 3-statement build is infrastructure, not the deliverable. The deliverable is the forecast + variance decomposition + narrative output.

## The locked business question (revised in Phase 1)
Which revenue driver — net customer volume, ARPU, or revenue retention quality (NRR/dollar retention) — carries the highest forecast risk over the next 4 quarters, and how much has each driver historically contributed to forecast error? Every piece of code you write should serve this question. If a feature doesn't help answer it, don't build it.

## Non-negotiable constraints — do not deviate without asking
1. **Company is locked**: HubSpot Inc. only. Do not substitute another company for convenience.
2. **Two data streams, not one.** Financial statement data comes from the SEC EDGAR Company Facts API (structured, `us-gaap` tags). KPI data (customer count, ASRPC, NRR, customer dollar retention) is NOT in that API — it must be manually compiled from earnings releases/10-Q MD&A text. Do not write a scraper that pretends this data is machine-readable from XBRL; it isn't, confirmed by direct research.
3. **Gross churn is not a driver — it's unobservable.** Phase 1 confirmed no source (press releases or call transcripts) ever discloses gross customer adds or gross churn — only net customer change. Do not derive a synthetic churn number. Instead, `net_new_customers` is the volume driver, and NRR/dollar retention (sourced from earnings call transcripts, `source='transcript'`) is the separate retention-quality driver. Every field still carries its source tag (`xbrl_api`, `press_release`, `transcript`, or `derived`) — never present a transcript-sourced range (e.g. "high 80s" → 86–89% band) as a fake precise point estimate.
4. **Every manually compiled KPI figure needs a source URL.** No exceptions. If you can't find the source, don't add the row.
5. **Verify XBRL tag names against the real API response before hardcoding them.** The field list in the plan file is a best-guess based on typical SaaS filing conventions, not a confirmed list. Pull the actual `us-gaap` keys for CIK 1404655 first and reconcile.
6. **Do not skip Phase 1 validation.** 3 spot-checked quarters must match the original filing numbers exactly before Phase 2 (modeling) starts. If ingestion is wrong, everything built on top of it is wrong.

## Build order (do not reorder)
1. Data ingestion (both streams) into DuckDB
2. Validate ingested data against source filings
3. Driver model (revenue from customer count × ASRPC, opex as % of revenue)
4. Forecast engine (rolling, scenario toggles)
5. Variance decomposition by driver
6. Streamlit dashboard (presentation layer — build last, don't let this eat time meant for modeling logic)
7. Backtest + written methodology/findings

## Tech stack
Python (requests, Pandas, NumPy), DuckDB, Streamlit, Plotly. No new tools beyond this — consistency with the author's existing portfolio projects (credit-risk-analysis) is intentional, not a limitation.

## Definition of done
Not "the dashboard renders." Done means: 12+ consecutive quarters of validated data, a working rolling forecast, variance decomposition that correctly attributes error to net customer volume / ARPU / retention quality, a backtest that proves the decomposition works on at least one real historical quarter, and a written methodology doc that honestly discloses why gross churn was dropped as a driver rather than faked.