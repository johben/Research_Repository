import pandas as pd
from services.validation_service import validate_tables

def test_validation_reports_missing_required_columns():
    issues=validate_tables({"universe.csv":pd.DataFrame({"Ticker":["RSKD"]})})
    assert any("missing required columns" in issue for issue in issues)

def test_validation_detects_duplicate_tickers():
    frame=pd.DataFrame({"Ticker":["RSKD","RSKD"],"Company":["Riskified","Riskified"],"Sector":["Fintech","Fintech"],"Research Status":["Priority Research","Priority Research"]})
    issues=validate_tables({"universe.csv":frame})
    assert any("duplicate tickers" in issue for issue in issues)
