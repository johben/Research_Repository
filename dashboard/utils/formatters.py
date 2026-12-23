import pandas as pd

def numeric_series(frame:pd.DataFrame,column:str)->pd.Series:
    if column not in frame: return pd.Series(dtype="float64")
    return pd.to_numeric(frame[column].replace("",pd.NA),errors="coerce")

def safe_unique(frame:pd.DataFrame,column:str)->list[str]:
    if column not in frame: return []
    return sorted(value for value in frame[column].dropna().astype(str).unique() if value.strip())
