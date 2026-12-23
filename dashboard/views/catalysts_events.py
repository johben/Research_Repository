from __future__ import annotations
import pandas as pd
import streamlit as st
from models.repository import RepositorySnapshot

def render(snapshot:RepositorySnapshot)->None:
    st.title("Catalysts & Events")
    df=snapshot.table("catalysts.csv")
    ipo=snapshot.table("ipo_tracker.csv")
    if df.empty: st.info("No catalyst records yet. Add dated, sourced events to catalysts.csv.")
    else:
        tickers=["All"]+sorted(df.get("Ticker",pd.Series(dtype=str)).astype(str).unique())
        selected=st.selectbox("Company",tickers)
        if selected!="All": df=df[df["Ticker"].astype(str)==selected]
        search=st.text_input("Search catalyst")
        if search:
            mask=df.astype(str).apply(lambda col:col.str.contains(search,case=False,na=False)).any(axis=1)
            df=df[mask]
        st.metric("Catalyst records",len(df))
        st.dataframe(df,use_container_width=True,hide_index=True)
        date_col=next((c for c in df.columns if c.lower() in ("date","event date","expected date","catalyst date")),None)
        if date_col:
            dates=pd.to_datetime(df[date_col],errors="coerce")
            dated=df.loc[dates.notna()].copy(); dated["Parsed date"]=dates[dates.notna()]
            if not dated.empty: st.subheader("Dated events"); st.dataframe(dated.sort_values("Parsed date"),use_container_width=True,hide_index=True)
    st.subheader("IPO, lock-up & potential supply")
    if ipo.empty: st.info("No IPO or lock-up events recorded.")
    else: st.dataframe(ipo,use_container_width=True,hide_index=True)
    st.caption("No dates, probabilities or impacts are inferred. Populate them only from verifiable sources.")
