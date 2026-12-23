from __future__ import annotations
import pandas as pd

REQUIRED_COLUMNS={
"universe.csv":{"Ticker","Company","Sector","Research Status"},
"research_scores.csv":{"Ticker","Category","Weight (points)","Rating (0-5)"},
"financial_metrics.csv":{"Ticker","Fiscal Period"},
"catalysts.csv":{"Ticker","Catalyst"},
"quarterly_review.csv":{"Ticker","Quarter"},
"priority_research.csv":{"Ticker","Company"},
"watchlist.csv":{"Ticker","Company"}}

def validate_tables(tables:dict[str,pd.DataFrame])->list[str]:
    issues=[]
    for path,required in REQUIRED_COLUMNS.items():
        frame=tables.get(path)
        if frame is None:
            issues.append(f"{path}: missing dataset."); continue
        # An empty scoring ledger is an intentional repository state until
        # evidence-backed ratings have been entered. Its headers must still
        # match the schema; other required datasets must contain records.
        if frame.empty and path != "research_scores.csv":
            issues.append(f"{path}: missing or empty dataset."); continue
        missing=sorted(required-set(frame.columns))
        if missing:
            issues.append(f"{path}: missing required columns: {', '.join(missing)}.")
    universe=tables.get("universe.csv",pd.DataFrame())
    if "Ticker" in universe and universe["Ticker"].duplicated().any():
        duplicates=sorted(universe.loc[universe["Ticker"].duplicated(),"Ticker"].astype(str).unique())
        issues.append(f"universe.csv: duplicate tickers: {', '.join(duplicates)}.")
    return issues
