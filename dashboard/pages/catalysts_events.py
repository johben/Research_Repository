import streamlit as st
from components.data_table import render_table
from models.repository import RepositorySnapshot

def render(snapshot:RepositorySnapshot)->None:
    st.title("Catalysts & Events"); catalysts=snapshot.table("catalysts.csv")
    if not catalysts.empty and "Ticker" in catalysts:
        ticker=st.selectbox("Company",["All"]+sorted(catalysts["Ticker"].dropna().astype(str).unique()))
        if ticker!="All": catalysts=catalysts[catalysts["Ticker"]==ticker]
    render_table(catalysts)
    st.subheader("IPO, lock-up and potential supply events")
    render_table(snapshot.table("ipo_tracker.csv"))
    st.caption("Unknown event dates remain as recorded; no dates are inferred.")
