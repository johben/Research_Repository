import streamlit as st
from components.data_table import render_table
from models.repository import RepositorySnapshot

def render(snapshot:RepositorySnapshot)->None:
    st.title("Research Monitoring")
    for label,path in [("Priority Research","priority_research.csv"),("Watchlist","watchlist.csv"),("Rejected candidates","rejected.csv")]:
        with st.expander(label,expanded=label=="Priority Research"): render_table(snapshot.table(path))
    st.subheader("Source register"); render_table(snapshot.table("sources/source-register.csv"))
    st.subheader("Universe evidence and review status")
    universe=snapshot.table("universe.csv")
    columns=["Ticker","Company","Market Cap USD","Market Cap As Of","Source URL","Last Reviewed","Notes"]
    render_table(universe[[column for column in columns if column in universe]])
