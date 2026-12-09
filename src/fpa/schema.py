"""DuckDB schema for the Driver-Based Rolling Forecast project.

Tables:
  financials_quarterly  — wide: one row per fiscal period, one column per XBRL tag.
                          Values in thousands of USD (EPS in USD/share).
  financials_meta       — long: per-cell provenance (source, derivation_method,
                          filing that supplied the value, unit). Every derived
                          cell carries source='derived' + derivation_method
                          (GEMINI.md constraint #3).
  kpi_quarterly         — Stream B: manually compiled KPIs with source URLs.
  derived_metrics       — derived KPIs (churn etc.) with derivation_method.
"""

CREATE_FINANCIALS = """
CREATE TABLE IF NOT EXISTS financials_quarterly (
    period_end              DATE PRIMARY KEY,
    fiscal_year             INTEGER NOT NULL,
    fiscal_quarter          INTEGER NOT NULL,
    -- Income statement (thousands USD)
    revenue                 DOUBLE,
    cost_of_revenue         DOUBLE,
    gross_profit            DOUBLE,
    research_development    DOUBLE,
    sales_marketing         DOUBLE,
    general_admin           DOUBLE,
    operating_income        DOUBLE,
    interest_expense        DOUBLE,
    interest_income         DOUBLE,
    net_income              DOUBLE,
    eps_diluted             DOUBLE,  -- USD per share
    -- Balance sheet (thousands USD, point-in-time)
    cash_equivalents        DOUBLE,
    short_term_investments  DOUBLE,
    accounts_receivable     DOUBLE,
    total_assets            DOUBLE,
    accounts_payable        DOUBLE,
    deferred_revenue        DOUBLE,
    long_term_debt          DOUBLE,
    convertible_notes_current DOUBLE,
    stockholders_equity     DOUBLE,
    total_liabilities       DOUBLE,
    -- Cash flow (thousands USD)
    op_cash_flow            DOUBLE,
    inv_cash_flow           DOUBLE,
    fin_cash_flow           DOUBLE,
    depreciation_amortization DOUBLE,
    share_based_comp        DOUBLE,
    -- Cash flow bridge items (thousands USD)
    cf_deferred_revenue     DOUBLE,
    cf_accounts_receivable  DOUBLE,
    cf_accounts_payable     DOUBLE,
    cf_accrued_liabilities  DOUBLE,
    cf_prepaid_other_assets DOUBLE,
    cf_deferred_compensation DOUBLE,
    cf_amort_sales_commissions DOUBLE,
    cf_amort_financing_costs DOUBLE,
    cf_deferred_income_tax  DOUBLE,
    capex                   DOUBLE,
    capex_software          DOUBLE
);
"""

CREATE_META = """
CREATE TABLE IF NOT EXISTS financials_meta (
    period_end      DATE NOT NULL,
    tag             VARCHAR NOT NULL,   -- us-gaap tag name
    source          VARCHAR NOT NULL,   -- 'xbrl_api' | 'derived'
    derivation_method VARCHAR,          -- NULL for direct API values
    unit            VARCHAR NOT NULL,   -- 'USD' | 'USD/shares'
    filed_date      DATE,
    form            VARCHAR,            -- '10-Q' | '10-K'
    PRIMARY KEY (period_end, tag)
);
"""

CREATE_KPI = """
CREATE TABLE IF NOT EXISTS kpi_quarterly (
    period_end              DATE PRIMARY KEY,
    fiscal_year             INTEGER NOT NULL,
    fiscal_quarter          INTEGER NOT NULL,
    customer_count          INTEGER,          -- end of period
    net_new_customers       INTEGER,          -- period
    asrpc                   DOUBLE,           -- average subscription revenue per customer, USD
    nrr                     DOUBLE,           -- net revenue retention, % (precise when disclosed)
    dollar_retention_low    DOUBLE,           -- customer dollar retention range low, %
    dollar_retention_high   DOUBLE,           -- customer dollar retention range high, %
    source                  VARCHAR NOT NULL, -- 'manual' | 'derived'
    source_url              VARCHAR           -- required for every manually compiled figure
);
"""

CREATE_DERIVED = """
CREATE TABLE IF NOT EXISTS derived_metrics (
    period_end          DATE NOT NULL,
    metric              VARCHAR NOT NULL,   -- e.g. 'churn_estimate'
    value               DOUBLE,
    derivation_method   VARCHAR NOT NULL,   -- formula used
    basis               VARCHAR,            -- e.g. 'dollar_retention_low/high midpoint'
    PRIMARY KEY (period_end, metric)
);
"""

ALL_DDL = [CREATE_FINANCIALS, CREATE_META, CREATE_KPI, CREATE_DERIVED]