from __future__ import annotations
import pandas as pd
import streamlit as st
from models.repository import RepositorySnapshot
from services.company_service import available_tickers,company_rows

def render(snapshot:RepositorySnapshot)->None:
    st.title("Company Deep Dive")
    tickers=available_tickers(snapshot)
    universe=snapshot.table("universe.csv")
    if "Ticker" in universe: tickers=sorted(set(tickers)|set(universe["Ticker"].astype(str)))
    if not tickers: st.info("No companies available."); return
    ticker=st.selectbox("Company",tickers)
    row=universe[universe["Ticker"].astype(str).str.upper()==ticker.upper()]
    if not row.empty:
        r=row.iloc[0]
        st.header(f"{ticker} · {r.get('Company','')}")
        cols=st.columns(4)
        for col,label,key in zip(cols,["Sector","Industry","Research Status","Market Cap USD"],["Sector","Industry","Research Status","Market Cap USD"]):
            col.metric(label,str(r.get(key,"—") or "—"))
    else: st.header(ticker)
    profile=snapshot.profiles.get(ticker,{})
    thesis=snapshot.theses.get(ticker,"")
    tabs=st.tabs(["Thesis & Profile","Financials","Quarterly Review","Catalysts"])
    with tabs[0]:
        if profile: st.json(profile)
        else: st.info("No company.yaml profile is available.")
        if thesis: st.markdown(thesis)
        else: st.info("No thesis.md is available.")
    with tabs[1]:
        df=company_rows(snapshot,"financial_metrics.csv",ticker)
        if df.empty: st.info("No financial metrics recorded for this company.")
        else:
            st.dataframe(df,use_container_width=True,hide_index=True)
            numeric=[c for c in df.columns if c not in ("Ticker","Fiscal Period","Source URL")]
            selected=st.selectbox("Metric to chart",numeric) if numeric else None
            if selected:
                chart=df[["Fiscal Period",selected]].copy()
                chart[selected]=pd.to_numeric(chart[selected].replace("",pd.NA),errors="coerce")
                st.line_chart(chart.set_index("Fiscal Period")[selected].dropna())
        st.caption("Keep GAAP/non-GAAP, fiscal periods, and weighted-average diluted/period-end shares distinct.")
    with tabs[2]:
        review=company_rows(snapshot,"quarterly_review.csv",ticker)
        if review.empty: st.info("No quarterly review recorded.")
        else: st.dataframe(review,use_container_width=True,hide_index=True)
    with tabs[3]:
        catalysts=snapshot.table("catalysts.csv")
        if "Ticker" in catalysts: catalysts=catalysts[catalysts["Ticker"].astype(str).str.upper()==ticker.upper()]
        if catalysts.empty: st.info("No catalysts recorded.")
        else: st.dataframe(catalysts,use_container_width=True,hide_index=True)
