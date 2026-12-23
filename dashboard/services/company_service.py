from __future__ import annotations
import pandas as pd
from models.repository import RepositorySnapshot

def available_tickers(snapshot:RepositorySnapshot)->list[str]:
    tickers=set(snapshot.profiles)|set(snapshot.theses)
    for path in ("financial_metrics.csv","quarterly_review.csv"):
        frame=snapshot.table(path)
        if "Ticker" in frame: tickers.update(frame["Ticker"].dropna().astype(str))
    return sorted(t for t in tickers if t)

def company_rows(snapshot:RepositorySnapshot,path:str,ticker:str)->pd.DataFrame:
    frame=snapshot.table(path)
    if "Ticker" not in frame: return pd.DataFrame()
    return frame[frame["Ticker"].astype(str).str.upper()==ticker.upper()].copy()
