import streamlit as st
from components.data_table import render_table
from models.repository import RepositorySnapshot
from services.pipeline_service import filter_universe
from utils.formatters import safe_unique

def render(snapshot:RepositorySnapshot)->None:
    st.title("Research Pipeline"); universe=snapshot.table("universe.csv")
    if universe.empty: st.warning("Universe dataset is unavailable."); return
    a,b,c=st.columns([1,1,2])
    sector=a.selectbox("Sector",["All"]+safe_unique(universe,"Sector"))
    status=b.selectbox("Research status",["All"]+safe_unique(universe,"Research Status"))
    query=c.text_input("Ticker or company")
    filtered=filter_universe(universe,sector,status,query)
    st.caption(f"{len(filtered)} of {len(universe)} companies")
    columns=["Ticker","Company","Exchange","Sector","Industry","Research Status","Priority","Market Cap USD","Market Cap As Of","ADV USD","Revenue Growth YoY %","Gross Margin %","FCF Margin %","Last Reviewed"]
    render_table(filtered[[column for column in columns if column in filtered]])
