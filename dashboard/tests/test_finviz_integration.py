from __future__ import annotations

import sqlite3

import pandas as pd
import pytest
from services.finviz_client import FinvizClient, FinvizConfig, FinvizError
from services.finviz_indicators import (
    _calculate_rsi,
    _wilder_average,
    calculate_technical_metrics,
)
from services.finviz_store import FinvizLocalStore


class FakeResponse:
    def __init__(
        self, text: str, status_code: int = 200, content_type: str = "text/csv"
    ) -> None:
        self.text = text
        self.status_code = status_code
        self.headers = {"Content-Type": content_type}


class FakeSession:
    def __init__(self, response: FakeResponse) -> None:
        self.response = response
        self.calls = []

    def get(self, url, params, timeout):
        self.calls.append((url, params, timeout))
        return self.response


def test_screener_csv_parsing_and_ticker_normalization():
    session = FakeSession(FakeResponse("No.,Ticker,Company\n1,msft,Microsoft\n"))
    client = FinvizClient(FinvizConfig(token="secret"), session=session)
    result = client.fetch_screener()
    assert result["Ticker"].tolist() == ["MSFT"]
    assert session.calls[0][1]["auth"] == "secret"


def test_ohlcv_parsing_sorting_and_integrity():
    csv = (
        "Date,Open,High,Low,Close,Volume\n"
        "01/03/2024,10,12,9,11,1000\n"
        "01/02/2024,9,11,8,10,900\n"
    )
    client = FinvizClient(
        FinvizConfig(token="secret"), session=FakeSession(FakeResponse(csv))
    )
    result = client.fetch_ohlcv("msft")
    assert result["Date"].is_monotonic_increasing
    assert result["Close"].tolist() == [10, 11]


def test_client_classifies_exact_ticker_not_found_response():
    from services.finviz_client import FinvizTickerNotFoundError

    client = FinvizClient(
        FinvizConfig(token="secret"),
        session=FakeSession(
            FakeResponse("Ticker not found.", status_code=400, content_type="text/plain")
        ),
    )
    with pytest.raises(FinvizTickerNotFoundError):
        client.fetch_ohlcv("VRME")


def test_client_keeps_other_http_400_as_generic_error():
    client = FinvizClient(
        FinvizConfig(token="secret"),
        session=FakeSession(
            FakeResponse("Bad request details", status_code=400, content_type="text/plain")
        ),
    )
    with pytest.raises(FinvizError, match="HTTP 400") as error:
        client.fetch_ohlcv("VRME")
    assert "Bad request details" not in str(error.value)
    assert "secret" not in str(error.value)


def test_client_error_does_not_include_token():
    client = FinvizClient(
        FinvizConfig(token="top-secret"),
        session=FakeSession(FakeResponse("denied", status_code=403)),
    )
    with pytest.raises(FinvizError) as error:
        client.fetch_screener()
    assert "top-secret" not in str(error.value)


def test_store_loads_source_attributed_technical_metrics(tmp_path):
    store = FinvizLocalStore(tmp_path / "finviz.sqlite3")
    metrics = {
        "Price USD": 12.5,
        "Price As Of": "2026-12-24",
        "RSI 14": 55.0,
    }
    store.save_metrics(
        "RSKD", metrics,
        "https://elite.finviz.com/export/stock?t=RSKD&p=d",
        source_type="finviz_ohlcv",
    )

    loaded = store.load_technical_metrics(["RSKD"])

    assert loaded.loc[0, "Ticker"] == "RSKD"
    assert loaded.loc[0, "Price USD"] == 12.5
    assert loaded.loc[0, "Technical Source Type"] == "finviz_ohlcv"
    assert loaded.loc[0, "Verified At"] == "2026-12-24"


def test_indicators_use_history_and_leave_insufficient_windows_missing():
    frame = pd.DataFrame(
        {
            "Date": pd.date_range("2024-01-01", periods=260, freq="B"),
            "Open": [100 + i for i in range(260)],
            "High": [102 + i for i in range(260)],
            "Low": [99 + i for i in range(260)],
            "Close": [101 + i for i in range(260)],
            "Volume": [1000 + i for i in range(260)],
        }
    )
    metrics = calculate_technical_metrics(frame)
    assert metrics["SMA 20 USD"] == pytest.approx(350.5)
    assert metrics["SMA 200 USD"] is not None
    assert metrics["52W High USD"] == 361.0
    assert metrics["52W Low USD"] == 107.0


def test_local_store_upserts_ohlcv_and_keeps_database_local(tmp_path):
    path = tmp_path / "finviz.sqlite3"
    store = FinvizLocalStore(path)
    frame = pd.DataFrame(
        {
            "Date": pd.to_datetime(["2024-01-02"]),
            "Open": [10.0],
            "High": [12.0],
            "Low": [9.0],
            "Close": [11.0],
            "Volume": [100.0],
        }
    )
    assert (
        store.save_ohlcv(
            "msft", frame, "https://elite.finviz.com/export/stock?t=MSFT&p=d"
        )
        == 1
    )
    assert store.load_ohlcv("MSFT").iloc[0]["Close"] == 11.0
    with sqlite3.connect(path) as connection:
        count = connection.execute("SELECT COUNT(*) FROM ohlcv_daily").fetchone()[0]
    assert count == 1


def test_wilder_average_uses_sma_seed_and_recursive_smoothing():
    values = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])

    result = _wilder_average(values, period=3)

    assert result.iloc[:2].isna().all()
    assert result.iloc[2] == pytest.approx(2.0)
    assert result.iloc[3] == pytest.approx(8.0 / 3.0)
    assert result.iloc[4] == pytest.approx(31.0 / 9.0)


def test_rsi_uses_classic_wilder_initialization():
    changes = [
        2,
        -1,
        3,
        -2,
        1,
        -3,
        2,
        -1,
        4,
        -2,
        1,
        -1,
        3,
        -2,
        2,
        -3,
        1,
        2,
        -1,
        3,
    ]

    close = pd.Series(
        [100.0] + [100.0 + sum(changes[: i + 1]) for i in range(len(changes))]
    )

    result = _calculate_rsi(close, period=14)

    assert result.iloc[:14].isna().all()
    assert result.iloc[-1] == pytest.approx(61.264091, abs=1e-6)


def test_rsi_handles_no_losses_no_gains_and_no_movement():
    rising = _calculate_rsi(pd.Series(range(100, 116)))
    falling = _calculate_rsi(pd.Series(range(116, 100, -1)))
    flat = _calculate_rsi(pd.Series([100.0] * 16))

    assert rising.iloc[-1] == pytest.approx(100.0)
    assert falling.iloc[-1] == pytest.approx(0.0)
    assert flat.iloc[-1] == pytest.approx(50.0)


def test_atr_uses_classic_wilder_initialization():
    high = [
        12,
        13,
        12,
        15,
        14,
        16,
        15,
        17,
        16,
        18,
        17,
        19,
        18,
        20,
        19,
        21,
        20,
        22,
        21,
        23,
    ]
    low = [
        10,
        11,
        9,
        12,
        11,
        13,
        12,
        14,
        13,
        15,
        14,
        16,
        15,
        17,
        16,
        18,
        17,
        19,
        18,
        20,
    ]
    close = [
        11,
        12,
        10,
        14,
        12,
        15,
        13,
        16,
        14,
        17,
        15,
        18,
        16,
        19,
        17,
        20,
        18,
        21,
        19,
        22,
    ]

    frame = pd.DataFrame(
        {
            "Date": pd.date_range("2024-01-01", periods=20, freq="B"),
            "Open": close,
            "High": high,
            "Low": low,
            "Close": close,
            "Volume": [1000] * 20,
        }
    )

    metrics = calculate_technical_metrics(frame)

    assert metrics["ATR 14 USD"] == pytest.approx(3.415069, abs=1e-6)


def test_rsi_and_atr_remain_missing_before_initialization():
    frame = pd.DataFrame(
        {
            "Date": pd.date_range("2024-01-01", periods=13, freq="B"),
            "Open": [100.0] * 13,
            "High": [102.0] * 13,
            "Low": [99.0] * 13,
            "Close": [101.0] * 13,
            "Volume": [1000] * 13,
        }
    )

    metrics = calculate_technical_metrics(frame)

    assert metrics["RSI 14"] is None
    assert metrics["ATR 14 USD"] is None
