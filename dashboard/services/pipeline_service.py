from __future__ import annotations
import pandas as pd

def filter_universe(frame:pd.DataFrame,sector:str="All",status:str="All",query:str="")->pd.DataFrame:
    result=frame.copy()
    if sector!="All" and "Sector" in result: result=result[result["Sector"]==sector]
    if status!="All" and "Research Status" in result: result=result[result["Research Status"]==status]
    if query.strip():
        term=query.strip()
        ticker=result.get("Ticker",pd.Series("",index=result.index)).astype(str)
        company=result.get("Company",pd.Series("",index=result.index)).astype(str)
        result=result[ticker.str.contains(term,case=False,na=False)|company.str.contains(term,case=False,na=False)]
    return result
