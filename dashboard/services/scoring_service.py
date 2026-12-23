from __future__ import annotations
import pandas as pd
from config.scoring_weights import SCORING_WEIGHTS

def score_ticker(frame:pd.DataFrame,ticker:str)->dict:
    rows=frame[frame["Ticker"].astype(str).str.upper()==ticker.upper()].copy()
    if rows.empty: return {"ticker":ticker,"coverage_points":0.0,"final_score":None,"complete":False}
    rows["rating"]=pd.to_numeric(rows["Rating (0-5)"].replace("",pd.NA),errors="coerce")
    rows["weight"]=pd.to_numeric(rows["Weight (points)"].replace("",pd.NA),errors="coerce")
    valid=rows[rows["rating"].notna()&rows["weight"].notna()]
    coverage=float(valid["weight"].sum())
    expected=set(SCORING_WEIGHTS)
    complete=expected.issubset(set(valid["Category"])) and all(
        valid.loc[valid["Category"]==category,"rating"].between(0,5).all()
        and valid.loc[valid["Category"]==category,"weight"].eq(weight).all()
        for category,weight in SCORING_WEIGHTS.items())
    final=None
    if complete:
        unique=valid.drop_duplicates("Category",keep="last").set_index("Category")
        final=sum(float(unique.loc[category,"rating"])*weight/5 for category,weight in SCORING_WEIGHTS.items())
    return {"ticker":ticker,"coverage_points":coverage,"final_score":final,"complete":complete}

def score_summary(frame:pd.DataFrame)->pd.DataFrame:
    if frame.empty or "Ticker" not in frame:
        return pd.DataFrame(columns=["Ticker","Evidence coverage (points)","Final score /100","Complete"])
    rows=[]
    for ticker in sorted(frame["Ticker"].dropna().astype(str).unique()):
        result=score_ticker(frame,ticker)
        rows.append({"Ticker":ticker,"Evidence coverage (points)":result["coverage_points"],"Final score /100":result["final_score"],"Complete":result["complete"]})
    return pd.DataFrame(rows)
