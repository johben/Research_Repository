from __future__ import annotations
import pandas as pd
import streamlit as st
from models.repository import RepositorySnapshot

def render(snapshot:RepositorySnapshot)->None:
    st.title("Executive Overview")
    st.caption("Discovery universe is not equivalent to verified eligibility or an investment recommendation.")
    universe=snapshot.table("universe.csv"); scores=snapshot.table("research_scores.csv")
    caps=pd.to_numeric(universe.get("Market Cap USD",pd.Series(dtype=str)).replace("",pd.NA),errors="coerce")
    sectors=universe["Sector"].replace("","Unclassified").value_counts() if "Sector" in universe else pd.Series(dtype=int)
    statuses=universe["Research Status"].replace("","Unclassified").value_counts() if "Research Status" in universe else pd.Series(dtype=int)
    a,b,c,d=st.columns(4)
    a.metric("Universe companies",len(universe)); b.metric("Sectors",len(sectors)); c.metric("Market caps populated",int(caps.notna().sum())); d.metric("Scored companies",scores["Ticker"].nunique() if "Ticker" in scores else 0)
    left,right=st.columns(2)
    with left: st.subheader("Companies by sector"); st.bar_chart(sectors)
    with right: st.subheader("Research status"); st.bar_chart(statuses)
    st.subheader("Dataset coverage")
    coverage=pd.DataFrame([{"Dataset":k,"Rows":len(v),"Status":"Empty by design" if k=="research_scores.csv" and v.empty else ("Empty" if v.empty else "Loaded")} for k,v in snapshot.tables.items()])
    st.dataframe(coverage,use_container_width=True,hide_index=True)
    if scores.empty: st.info("Scoring ledger is intentionally empty until evidence-backed assessments are published.")
    if snapshot.validation_issues:
        st.warning("Repository validation issues")
        for issue in snapshot.validation_issues: st.write(f"- {issue}")
