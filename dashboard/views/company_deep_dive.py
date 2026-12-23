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


def _table(frame: pd.DataFrame) -> None:
    if frame.empty:
        st.info("No records available. Research coverage is pending.")
    else:
        st.dataframe(frame, width="stretch", hide_index=True)


def render(snapshot: RepositorySnapshot) -> None:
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

    st.header(f"{ticker} · {name}")
    st.caption(" · ".join(filter(None, [
        _value(profile.get("exchange") or row.get("Exchange")),
        _value(profile.get("sector") or row.get("Sector")),
        _value(profile.get("industry") or row.get("Industry")),
    ])))

    financials = company_document(snapshot, ticker, "financials.csv")\n    if financials is None:\n        financials = company_rows(snapshot, "financial_metrics.csv", ticker)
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

    metrics = st.columns(5)
    metrics[0].metric("Market cap (USD)", _value(market_cap))
    metrics[1].metric("Research status", _value(profile.get("research_status") or row.get("Research Status")))
    metrics[2].metric("Revenue growth", _value(latest.get("Revenue Growth YoY %")))
    metrics[3].metric("Gross margin", _value(latest.get("Gross Margin %")))
    metrics[4].metric("Latest period", _value(latest_period))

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
            st.dataframe(financials, width="stretch", hide_index=True)
            numeric_columns = [
                column for column in financials.columns
                if column not in ("Ticker", "Fiscal Period", "Source URL", "Filing Date", "Data As Of", "GAAP / Non-GAAP", "Notes")
                and pd.to_numeric(financials[column], errors="coerce").notna().any()
            ]
            if numeric_columns and "Fiscal Period" in financials.columns:
                metric = st.selectbox("Metric chart", numeric_columns, key=f"metric_{ticker}")
                chart = financials[["Fiscal Period", metric]].copy()
                chart[metric] = pd.to_numeric(chart[metric], errors="coerce")
                chart = chart.dropna(subset=[metric])
                if not chart.empty:
                    st.bar_chart(chart.set_index("Fiscal Period")[metric])
            st.caption("Preserve fiscal period, units, GAAP/non-GAAP basis and share-count definitions. Do not interpret blank values as zero.")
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
