import pandas as pd

from services.matching_views_service import (
    classify_fiscal_period,
    prepare_financial_history,
)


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


def test_period_classification_separates_quarterly_ytd_and_annual():
    assert classify_fiscal_period("Q3 2026") == ("Quarterly", 2026, 3)
    assert classify_fiscal_period("9M 2026") == ("YTD", 2026, 9)
    assert classify_fiscal_period("FY 2025") == ("Annual", 2025, 12)


def test_financial_history_sorts_and_labels_period_bases():
    source = pd.DataFrame([
        {"Ticker": "RSKD", "Fiscal Period": "9M 2026", "Revenue USD M": "302.140"},
        {"Ticker": "RSKD", "Fiscal Period": "Q3 2026", "Revenue USD M": "115.181"},
    ])
    result = prepare_financial_history(source)
    assert result["Fiscal Period"].tolist() == ["Q3 2026", "9M 2026"]
    assert result["Period Type"].tolist() == ["Quarterly", "YTD"]
