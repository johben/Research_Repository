from __future__ import annotations
import pandas as pd
import streamlit as st
from models.repository import RepositorySnapshot

def render(snapshot:RepositorySnapshot)->None:
    st.title("Research Monitoring")
    universe=snapshot.table("universe.csv")
    sources=snapshot.table("sources/source-register.csv")
    priority=snapshot.table("priority_research.csv")
    watch=snapshot.table("watchlist.csv")
    rejected=snapshot.table("rejected.csv")
    c=st.columns(4)
    for col,label,frame in zip(c,["Priority Research","Watchlist","Rejected","Sources registered"],[priority,watch,rejected,sources]): col.metric(label,len(frame))
    st.subheader("Source register")
    if sources.empty: st.info("No sources registered.")
    else:
        if "Ticker" in sources:
            options=["All"]+sorted(sources["Ticker"].astype(str).unique())
            ticker=st.selectbox("Filter source ticker",options)
            if ticker!="All": sources=sources[sources["Ticker"].astype(str)==ticker]
        st.dataframe(sources,use_container_width=True,hide_index=True)
    st.subheader("Coverage & stale research")
    if universe.empty: st.info("Universe unavailable.")
    else:
        cols=[c for c in ["Ticker","Company","Market Cap USD","Market Cap As Of","Last Reviewed","Source URL","Notes"] if c in universe]
        data=universe[cols].copy()
        review_col=next((c for c in data.columns if c.lower() in ("last reviewed","last_reviewed")),None)
        if review_col:
            dates=pd.to_datetime(data[review_col],errors="coerce")
            data["Review status"]=dates.apply(lambda d:"Missing date" if pd.isna(d) else ("Review due" if (pd.Timestamp.now(tz="UTC").tz_localize(None)-d).days>90 else "Recent"))
        st.dataframe(data,use_container_width=True,hide_index=True)
    for label,path in [("Priority research","priority_research.csv"),("Watchlist","watchlist.csv"),("Rejected candidates","rejected.csv")]:
        with st.expander(label): st.dataframe(snapshot.table(path),use_container_width=True,hide_index=True)
