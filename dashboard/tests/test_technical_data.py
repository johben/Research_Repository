from datetime import date
import pandas as pd

from services.technical_data_service import (
    combine_technical_sources, prepare_technical_data,
    validate_technical_data, technical_coverage,
)


def _row(**overrides):
    row = {
        "Ticker": "RSKD", "Price USD": "10.5", "Price As Of": "2026-12-22",
        "RSI 14": "55", "ATR 14 USD": "1.2", "52W High USD": "12",
        "52W Low USD": "5", "Technical Source URL": "https://example.com",
        "Technical Source Type": "vendor", "Verified At": "2026-12-22",
    }
    row.update(overrides)
    return row


def test_prepare_normalizes_ticker_and_numeric_values():
    result = prepare_technical_data(pd.DataFrame([_row(Ticker=" rskd ")]))
    assert result.loc[0, "Ticker"] == "RSKD"
    assert result.loc[0, "Price USD"] == 10.5
    assert pd.isna(result.loc[0, "SMA 50 USD"])


def test_validation_accepts_current_source_backed_record():
    assert validate_technical_data(pd.DataFrame([_row()]), as_of=date(2026, 12, 23)) == []


def test_validation_flags_stale_observation():
    issues = validate_technical_data(pd.DataFrame([_row(**{"Price As Of": "2026-12-01"})]), as_of=date(2026, 12, 23))
    assert any("older than" in issue for issue in issues)


def test_validation_flags_duplicate_observations():
    issues = validate_technical_data(pd.DataFrame([_row(), _row()]), as_of=date(2026, 12, 23))
    assert any("duplicate" in issue for issue in issues)


def test_validation_flags_invalid_rsi_and_missing_source():
    issues = validate_technical_data(pd.DataFrame([_row(**{"RSI 14": "120", "Technical Source URL": ""})]), as_of=date(2026, 12, 23))
    assert any("RSI" in issue for issue in issues)
    assert any("source URL" in issue for issue in issues)


def test_coverage_counts_only_recorded_tickers():
    frame = pd.DataFrame([_row()])
    assert technical_coverage(frame, ["RSKD", "AEHR"]) == {
        "companies": 2, "with_observations": 1, "without_observations": 1
    }



def test_local_observation_takes_precedence_for_same_ticker_and_date():
    repository = pd.DataFrame([_row(**{"Price USD": "10.0", "Technical Source Type": "repository"})])
    local = pd.DataFrame([_row(**{"Price USD": "11.0", "Technical Source Type": "finviz_ohlcv"})])

    result = combine_technical_sources(repository, local)

    assert len(result) == 1
    assert result.loc[0, "Price USD"] == 11.0
    assert result.loc[0, "Technical Source Type"] == "finviz_ohlcv"
