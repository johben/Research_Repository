import pandas as pd
from services.validation_service import validate_tables

def test_validation_reports_missing_required_columns():
    issues=validate_tables({"universe.csv":pd.DataFrame({"Ticker":["RSKD"]})})
    assert any("missing required columns" in issue for issue in issues)

def test_validation_detects_duplicate_tickers():
    frame=pd.DataFrame({"Ticker":["RSKD","RSKD"],"Company":["Riskified","Riskified"],"Sector":["Fintech","Fintech"],"Research Status":["Priority Research","Priority Research"]})
    issues=validate_tables({"universe.csv":frame})
    assert any("duplicate tickers" in issue for issue in issues)

def test_empty_scoring_ledger_with_schema_is_valid():
    columns=["Ticker","Category","Weight (points)","Rating (0-5)"]
    issues=validate_tables({"research_scores.csv":pd.DataFrame(columns=columns)})
    assert not any("research_scores.csv" in issue for issue in issues)

def test_empty_scoring_ledger_with_missing_schema_is_invalid():
    issues=validate_tables({"research_scores.csv":pd.DataFrame(columns=["Ticker"])})
    assert any("research_scores.csv: missing required columns" in issue for issue in issues)
