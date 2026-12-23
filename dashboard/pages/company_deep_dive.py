import streamlit as st
from components.data_table import render_table
from models.repository import RepositorySnapshot
from services.company_service import available_tickers,company_rows

def render(snapshot:RepositorySnapshot)->None:
    st.title("Company Deep Dive"); tickers=available_tickers(snapshot)
    if not tickers: st.info("No company profiles, theses or financial records are available."); return
    ticker=st.selectbox("Company",tickers); st.header(ticker)
    profile=snapshot.profiles.get(ticker)
    if profile:
        with st.expander("Company profile",expanded=True): st.json(profile)
    else: st.info("No company.yaml profile found.")
    thesis_tab,metrics_tab,review_tab=st.tabs(["Investment thesis","Financial metrics","Quarterly review"])
    with thesis_tab: st.markdown(snapshot.theses.get(ticker,"No thesis.md found."))
    with metrics_tab:
        render_table(company_rows(snapshot,"financial_metrics.csv",ticker))
        st.caption("GAAP/non-GAAP and weighted-average diluted/period-end shares are not interchangeable.")
    with review_tab: render_table(company_rows(snapshot,"quarterly_review.csv",ticker))
