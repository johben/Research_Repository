import pandas as pd

from services.matching_views_service import prepare_financial_history


def test_financial_history_filters_tickers_and_parses_numeric_values():
    source = pd.DataFrame([
        {"Ticker": "rskd", "Fiscal Period": "Q3 2026", "Revenue USD M": "115.181", "Gross Margin %": "42.8"},
        {"Ticker": "AEHR", "Fiscal Period": "Q2 2026", "Revenue USD M": "", "Gross Margin %": ""},
    ])
    result = prepare_financial_history(source, ["RSKD"])
    assert result["Ticker"].tolist() == ["RSKD"]
    assert result["Revenue USD M"].iloc[0] == 115.181
    assert result["Gross Margin %"].iloc[0] == 42.8


def test_financial_history_preserves_missing_values_as_na():
    source = pd.DataFrame([{"Ticker": "RSKD", "Revenue USD M": "", "Free Cash Flow USD M": ""}])
    result = prepare_financial_history(source)
    assert pd.isna(result["Revenue USD M"].iloc[0])
    assert pd.isna(result["Free Cash Flow USD M"].iloc[0])


def test_financial_history_handles_missing_or_empty_dataset():
    assert prepare_financial_history(pd.DataFrame()).empty
    assert prepare_financial_history(pd.DataFrame([{"Company": "No ticker"}])).empty
