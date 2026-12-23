import pandas as pd
import streamlit as st
from components.data_table import render_table
from components.kpi import render_kpis
from models.repository import RepositorySnapshot
from utils.formatters import numeric_series

def render(snapshot:RepositorySnapshot)->None:
    universe=snapshot.table("universe.csv"); scores=snapshot.table("research_scores.csv")
    caps=numeric_series(universe,"Market Cap USD")
    sectors=universe["Sector"].replace("","Unclassified").value_counts() if "Sector" in universe else pd.Series(dtype=int)
    statuses=universe["Research Status"].replace("","Unclassified").value_counts() if "Research Status" in universe else pd.Series(dtype=int)
    st.title("Executive Overview")
    st.caption("Discovery universe is not equivalent to verified eligibility or an investment recommendation.")
    render_kpis([("Universe companies",len(universe)),("Sectors represented",len(sectors)),("Market caps populated",int(caps.notna().sum())),("Tickers with score records",scores["Ticker"].nunique() if "Ticker" in scores else 0)])
    left,right=st.columns(2)
    with left:
        st.subheader("Companies by sector")
        if not sectors.empty: st.bar_chart(sectors)
    with right:
        st.subheader("Research status")
        if not statuses.empty: st.bar_chart(statuses)
    st.subheader("Data coverage")
    render_table(pd.DataFrame({"Dataset":list(snapshot.tables),"Rows":[len(v) for v in snapshot.tables.values()]}))
    if scores.empty:
        st.info("Scoring ledger is intentionally empty. Scores will appear after all required categories have evidence-backed ratings; missing evidence is not treated as zero.")
    if snapshot.validation_issues:
        st.warning("Repository data validation reported issues.")
        for issue in snapshot.validation_issues: st.write(f"- {issue}")
