from __future__ import annotations
from io import StringIO
import pandas as pd
import streamlit as st
from config.scoring_weights import SCORING_WEIGHTS
from models.repository import RepositorySnapshot
from services.scoring_service import score_summary

def render(snapshot:RepositorySnapshot)->None:
    st.title("Scoring Matrix")
    st.caption("Evidence-led 100-point framework. Blank ratings remain N/A; no score is imputed.")
    universe=snapshot.table("universe.csv")
    scores=snapshot.table("research_scores.csv")
    tickers=sorted(set(universe.get("Ticker",pd.Series(dtype=str)).astype(str))|set(scores.get("Ticker",pd.Series(dtype=str)).astype(str)))
    if not tickers: st.info("No tickers available in the repository."); return
    ticker=st.selectbox("Company to evaluate",tickers,key="score_ticker")
    existing=scores[scores.get("Ticker",pd.Series(dtype=str)).astype(str).str.upper()==ticker.upper()] if not scores.empty else pd.DataFrame()
    existing_map={str(r["Category"]):r for _,r in existing.iterrows()} if not existing.empty else {}
    st.subheader(f"Evidence assessment · {ticker}")
    st.info("This is a local draft. Export the completed assessment and review it before adding records to research_scores.csv. The dashboard does not write to GitHub.")
    records=[]
    with st.form("score_assessment"):
        for category,weight in SCORING_WEIGHTS.items():
            old=existing_map.get(category,{})
            c1,c2,c3=st.columns([3,1,2])
            c1.markdown(f"**{category}**")
            c1.caption(f"Weight: {weight} points")
            prior=pd.to_numeric(old.get("Rating (0-5)",None),errors="coerce")
            rating=c2.selectbox("Rating",["N/A",0,1,2,3,4,5],index=(int(prior)+1 if pd.notna(prior) and 0<=prior<=5 else 0),key=f"rating_{category}")
            evidence=c3.text_input("Evidence / source reference",value=str(old.get("Evidence","")),key=f"evidence_{category}")
            records.append((category,weight,rating,evidence))
        submitted=st.form_submit_button("Calculate draft assessment",type="primary")
    if submitted:
        valid=[x for x in records if x[2]!="N/A" and str(x[3]).strip()]
        coverage=sum(x[1] for x in valid)
        final=sum(float(x[2])*x[1]/5 for x in valid) if len(valid)==len(SCORING_WEIGHTS) else None
        st.metric("Evidence coverage",f"{coverage}/100")
        if final is None: st.warning("Incomplete assessment: final score withheld until all nine ratings have evidence references.")
        else: st.metric("Draft score",f"{final:.1f}/100")
        draft=pd.DataFrame([{"Ticker":ticker,"Category":cat,"Weight (points)":weight,"Rating (0-5)":rating if rating!="N/A" else "","Evidence":evidence} for cat,weight,rating,evidence in records])
        st.download_button("Download assessment CSV",draft.to_csv(index=False).encode("utf-8"),file_name=f"{ticker.lower()}_scoring_draft.csv",mime="text/csv")
    st.subheader("Repository scoring ledger")
    if scores.empty: st.info("No published scoring records yet.")
    else:
        st.dataframe(score_summary(scores),use_container_width=True,hide_index=True)
    st.subheader("Canonical weights")
    st.dataframe(pd.DataFrame([{"Category":k,"Weight":v} for k,v in SCORING_WEIGHTS.items()]),use_container_width=True,hide_index=True)
