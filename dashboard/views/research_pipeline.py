from __future__ import annotations
import pandas as pd
import streamlit as st
from models.repository import RepositorySnapshot
from services.pipeline_service import filter_universe
from utils.formatters import safe_unique

def render(snapshot:RepositorySnapshot)->None:
    st.title("Research Pipeline")
    df=snapshot.table("universe.csv")
    if df.empty: st.warning("Universe dataset is unavailable."); return
    a,b,c,d=st.columns([1,1,2,1])
    sector=a.selectbox("Sector",["All"]+safe_unique(df,"Sector"))
    status=b.selectbox("Status",["All"]+safe_unique(df,"Research Status"))
    query=c.text_input("Ticker or company")
    priority=d.selectbox("Priority",["All"]+safe_unique(df,"Priority"))
    result=filter_universe(df,sector,status,query)
    if priority!="All" and "Priority" in result: result=result[result["Priority"].astype(str)==priority]
    st.metric("Companies matching filters",len(result))
    if "Market Cap USD" in result:
        caps=pd.to_numeric(result["Market Cap USD"].replace("",pd.NA),errors="coerce")
        st.caption(f"Market cap populated: {caps.notna().sum()} / {len(result)}")
    cols=[c for c in ["Ticker","Company","Exchange","Sector","Industry","Research Status","Priority","Market Cap USD","Market Cap As Of","ADV USD","Revenue Growth YoY %","Gross Margin %","FCF Margin %","Last Reviewed"] if c in result]
    st.dataframe(result[cols],use_container_width=True,hide_index=True)
    st.download_button("Export filtered pipeline",result.to_csv(index=False).encode("utf-8"),"research_pipeline_filtered.csv","text/csv")
