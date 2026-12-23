from __future__ import annotations

import pandas as pd
import streamlit as st

from config.scoring_weights import SCORING_WEIGHTS
from models.repository import RepositorySnapshot
from services.company_service import (
    available_tickers, company_document, company_rows, score_coverage,
)


def _value(value) -> str:
    if value is None or str(value).strip().lower() in ("", "none", "null", "nan"):
        return "N/A"
    return str(value)


def _number(value):
    try:
        number = float(str(value).replace(",", "").strip())
        return number if pd.notna(number) else None
    except (TypeError, ValueError):
        return None


def _money(value, suffix: str = "") -> str:
    number = _number(value)
    if number is None:
        return "N/A"
    absolute = abs(number)
    if absolute >= 1_000_000_000:
        return f"${number / 1_000_000_000:,.2f}B{suffix}"
    if absolute >= 1_000_000:
        return f"${number / 1_000_000:,.2f}M{suffix}"
    if absolute >= 1_000:
        return f"${number:,.0f}{suffix}"
    return f"${number:,.2f}{suffix}"


def _percent(value) -> str:
    number = _number(value)
    return "N/A" if number is None else f"{number:,.1f}%"


def _period_label(value) -> str:
    text = _value(value)
    if text == "N/A":
        return text
    try:
        parsed = pd.Period(text, freq="Q")
        return f"Q{parsed.quarter} {parsed.year}"
    except (ValueError, TypeError):
        return text


def _table(frame: pd.DataFrame) -> None:
    if frame.empty:
        st.info("No records available. Research coverage is pending.")
    else:
        st.dataframe(frame, width="stretch", hide_index=True)


def _inject_styles() -> None:
    st.markdown(
        """
        <style>
        .block-container {padding-top: 2rem; padding-bottom: 3rem; max-width: 1500px;}
        .company-eyebrow {color:#8492a6; font-size:.82rem; letter-spacing:.08em;
            text-transform:uppercase; font-weight:650; margin-bottom:.2rem;}
        .company-subtitle {color:#8492a6; font-size:.94rem; margin-top:-.55rem;}
        div[data-testid="stMetric"] {background:linear-gradient(145deg,
            rgba(25,45,75,.055), rgba(20,155,145,.045));
            border:1px solid rgba(120,140,160,.20); border-radius:12px;
            padding:14px 16px; min-height:112px;}
        div[data-testid="stMetricLabel"] p {font-size:.78rem; color:#718096;}
        div[data-testid="stMetricValue"] {font-size:1.65rem; font-weight:700;}
        div[data-testid="stTabs"] button {font-weight:600;}
        div[data-testid="stDataFrame"] {border:1px solid rgba(120,140,160,.18);
            border-radius:10px; overflow:hidden;}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render(snapshot: RepositorySnapshot) -> None:
    _inject_styles()
    st.title("Company Deep Dive")
    st.caption("Fundamental research workspace · GitHub is the source of truth")

    universe = snapshot.table("universe.csv")
    tickers = available_tickers(snapshot)
    if not tickers:
        st.info("No companies found in the repository universe.")
        return

    ticker = st.selectbox("Company", tickers, key="deep_dive_ticker")
    company_rows_universe = (
        universe[universe["Ticker"].astype(str).str.upper() == ticker.upper()]
        if "Ticker" in universe.columns else pd.DataFrame()
    )
    row = company_rows_universe.iloc[0].to_dict() if not company_rows_universe.empty else {}
    profile = snapshot.profiles.get(ticker, {})
    name = _value(profile.get("company_name") or row.get("Company") or ticker)

    st.markdown('<div class="company-eyebrow">Selected company</div>', unsafe_allow_html=True)
    st.header(f"{ticker} · {name}")
    subtitle = " · ".join(filter(None, [
        _value(profile.get("exchange") or row.get("Exchange")),
        _value(profile.get("sector") or row.get("Sector")),
        _value(profile.get("industry") or row.get("Industry")),
    ]))
    st.markdown(f'<div class="company-subtitle">{subtitle}</div>', unsafe_allow_html=True)

    financials = company_document(snapshot, ticker, "financials.csv")
    if financials is None:
        financials = company_rows(snapshot, "financial_metrics.csv", ticker)
    quarterly = company_rows(snapshot, "quarterly_review.csv", ticker)
    catalysts = company_document(snapshot, ticker, "catalysts.csv")
    if catalysts is None:
        catalysts = company_rows(snapshot, "catalysts.csv", ticker)
    sources = company_document(snapshot, ticker, "sources.csv")
    if sources is None:
        sources = snapshot.table("sources/source-register.csv")
        if "ticker" in sources.columns:
            sources = sources[sources["ticker"].astype(str).str.upper() == ticker.upper()]
        elif "Ticker" in sources.columns:
            sources = sources[sources["Ticker"].astype(str).str.upper() == ticker.upper()]

    score_data = score_coverage(snapshot.table("research_scores.csv"), ticker, SCORING_WEIGHTS)
    market_cap = profile.get("market_cap_usd") or row.get("Market Cap USD")
    latest_period = profile.get("latest_reported_period") or (
        financials["Fiscal Period"].iloc[0] if not financials.empty and "Fiscal Period" in financials else None
    )
    latest = financials.iloc[0].to_dict() if not financials.empty else {}
    research_status = _value(profile.get("research_status") or row.get("Research Status"))
    revenue_growth = _percent(latest.get("Revenue Growth YoY %"))
    gross_margin = _percent(latest.get("Gross Margin %"))

    st.markdown("#### At a glance")
    metrics = st.columns(5)
    metric_values = [
        ("Market cap (USD)", _money(market_cap)),
        ("Research status", research_status),
        ("Revenue growth", revenue_growth),
        ("Gross margin", gross_margin),
        ("Latest period", _period_label(latest_period)),
    ]
    for column, (label, value) in zip(metrics, metric_values):
        with column:
            st.metric(label, value)

    tabs = st.tabs([
        "Business Overview", "Financial Performance", "Investment Thesis",
        "Valuation", "Catalysts & Risks", "Research Score", "Sources",
    ])

    with tabs[0]:
        st.subheader("Business model")
        summary = profile.get("business_summary")
        st.write(summary if summary else "Business summary not documented yet.")
        left, right = st.columns(2)
        with left:
            st.markdown("**Corporate profile**")
            fields = [
                ("Exchange", "exchange"), ("Country", "country_of_incorporation"),
                ("Industry", "industry"), ("IPO date", "ipo_date"), ("SEC CIK", "sec_cik"),
            ]
            for label, key in fields:
                st.write(f"**{label}:** {_value(profile.get(key) or row.get(label))}")
        with right:
            st.markdown("**Research metadata**")
            for label, key in [
                ("Status", "research_status"), ("Priority", "priority"),
                ("Latest filing", "latest_filing_date"), ("Data quality", "data_quality"),
            ]:
                st.write(f"**{label}:** {_value(profile.get(key))}")
        st.markdown("**Repository coverage**")
        st.write(f"Profile: {'Available' if profile else 'Missing'} · Thesis: {'Available' if snapshot.theses.get(ticker) else 'Missing'} · Financial periods: {len(financials)} · Quarterly reviews: {len(quarterly)}")

    with tabs[1]:
        st.subheader("Financial performance")
        if financials.empty:
            st.info("No financial metrics recorded for this company. Add evidence-backed rows to financial_metrics.csv.")
        else:
            chart_columns = [
                column for column in financials.columns
                if column not in ("Ticker", "Fiscal Period", "Source URL", "Filing Date", "Data As Of", "GAAP / Non-GAAP", "Notes")
                and pd.to_numeric(financials[column], errors="coerce").notna().any()
            ]
            st.markdown("**Key financial indicators**")
            if chart_columns:
                preferred = [name for name in [
                    "Revenue USD M", "Gross Profit USD M", "Adjusted EBITDA USD M",
                    "Free Cash Flow USD M", "Operating Income USD M", "Net Income USD M",
                ] if name in chart_columns]
                key_columns = preferred[:4] or chart_columns[:4]
                kpi_cols = st.columns(len(key_columns))
                for column, metric_name in zip(kpi_cols, key_columns):
                    value = _number(latest.get(metric_name))
                    display = "N/A" if value is None else f"{value:,.2f}"
                    if "USD M" in metric_name:
                        display = "N/A" if value is None else f"${value:,.2f}M"
                    elif "Margin" in metric_name or "Growth" in metric_name:
                        display = _percent(value)
                    with column:
                        st.metric(metric_name.replace(" USD M", ""), display)

            st.markdown("**Financial history**")
            st.dataframe(financials, width="stretch", hide_index=True)
            if chart_columns and "Fiscal Period" in financials.columns:
                metric = st.selectbox("Trend metric", chart_columns, key=f"metric_{ticker}")
                chart = financials[["Fiscal Period", metric]].copy()
                chart[metric] = pd.to_numeric(chart[metric], errors="coerce")
                chart = chart.dropna(subset=[metric])
                if not chart.empty:
                    st.line_chart(chart.set_index("Fiscal Period")[metric], height=280)
            st.caption("Values retain the source dataset's units and accounting basis. Compare periods carefully; YTD and quarterly figures are not interchangeable.")
        st.subheader("Quarterly review")
        _table(quarterly)

    with tabs[2]:
        thesis = company_document(snapshot, ticker, "thesis.md", snapshot.theses.get(ticker, ""))
        if thesis:
            st.markdown(thesis)
        else:
            st.info("No investment thesis is documented yet.")
        risks = company_document(snapshot, ticker, "risks.md", "")
        if risks:
            st.subheader("Risk register")
            st.markdown(risks)

    with tabs[3]:
        valuation = company_document(snapshot, ticker, "valuation.yaml", {})
        if not valuation:
            st.info("No valuation model is documented. Market cap, enterprise value and multiples are not inferred.")
        else:
            st.json(valuation)
        st.caption("Valuation should include price/date, market cap, cash, debt, diluted shares, EV and scenario assumptions with source references.")

    with tabs[4]:
        st.subheader("Catalysts")
        _table(catalysts if isinstance(catalysts, pd.DataFrame) else pd.DataFrame())
        st.subheader("Risk register")
        risks = company_document(snapshot, ticker, "risks.md", "")
        if risks:
            st.markdown(risks)
        else:
            st.info("No separate risks.md is available. Review thesis risk sections where present.")

    with tabs[5]:
        st.subheader("Evidence-backed research score")
        st.metric("Evidence coverage", f"{score_data['completed_categories']}/{len(SCORING_WEIGHTS)} categories · {score_data['coverage_points']}/100 points")
        if score_data["final_score"] is None:
            st.warning("Final score withheld: all nine categories need valid 0–5 ratings, canonical weights and evidence references.")
        else:
            st.metric("Final score", f"{score_data['final_score']:.1f}/100")
        scores = snapshot.table("research_scores.csv")
        if not scores.empty and "Ticker" in scores.columns:
            _table(scores[scores["Ticker"].astype(str).str.upper() == ticker.upper()])
        else:
            st.info("No published score records.")

    with tabs[6]:
        st.subheader("Source register")
        _table(sources if isinstance(sources, pd.DataFrame) else pd.DataFrame())
        st.caption("Record source URL, publication date and data-as-of date for every material claim.")
