import pandas as pd
import streamlit as st
from components.data_table import render_table
from config.scoring_weights import SCORING_WEIGHTS
from models.repository import RepositorySnapshot
from services.scoring_service import score_summary

def render(snapshot:RepositorySnapshot)->None:
    st.title("Scoring Matrix")
    st.caption("A final score requires all nine categories, valid 0–5 ratings and canonical weights.")
    scores=snapshot.table("research_scores.csv")
    if scores.empty: st.info("No scoring records yet. Missing evidence is not treated as zero.")
    else:
        render_table(score_summary(scores))
        ticker=st.selectbox("Inspect company",sorted(scores["Ticker"].dropna().astype(str).unique()))
        selected=scores[scores["Ticker"]==ticker].copy()
        selected["Rating (0-5)"]=pd.to_numeric(selected["Rating (0-5)"].replace("",pd.NA),errors="coerce")
        if "Category" in selected: st.bar_chart(selected.set_index("Category")[["Rating (0-5)"]])
    st.subheader("Scoring weights")
    render_table(pd.DataFrame([{"Category":k,"Weight (points)":v} for k,v in SCORING_WEIGHTS.items()]))
