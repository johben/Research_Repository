from __future__ import annotations

import sqlite3

import pandas as pd
import pytest

from services.finviz_client import FinvizClient, FinvizConfig, FinvizError
from services.finviz_indicators import calculate_technical_metrics
from services.finviz_store import FinvizLocalStore


class FakeResponse:
    def __init__(self, text: str, status_code: int = 200, content_type: str = "text/csv") -> None:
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
    client = FinvizClient(FinvizConfig(token="secret"), session=FakeSession(FakeResponse(csv)))
    result = client.fetch_ohlcv("msft")
    assert result["Date"].is_monotonic_increasing
    assert result["Close"].tolist() == [10, 11]


def test_client_error_does_not_include_token():
    client = FinvizClient(
        FinvizConfig(token="top-secret"),
        session=FakeSession(FakeResponse("denied", status_code=403)),
    )
    with pytest.raises(FinvizError) as error:
        client.fetch_screener()
    assert "top-secret" not in str(error.value)


def test_indicators_use_history_and_leave_insufficient_windows_missing():
    frame = pd.DataFrame({
        "Date": pd.date_range("2024-01-01", periods=260, freq="B"),
        "Open": [100 + i for i in range(260)],
        "High": [102 + i for i in range(260)],
        "Low": [99 + i for i in range(260)],
        "Close": [101 + i for i in range(260)],
        "Volume": [1000 + i for i in range(260)],
    })
    metrics = calculate_technical_metrics(frame)
    assert metrics["SMA 20 USD"] == pytest.approx(sum(range(341, 361)) / 20 + 100)
    assert metrics["SMA 200 USD"] is not None
    assert metrics["52W High USD"] == 361.0
    assert metrics["52W Low USD"] == 99.0


def test_local_store_upserts_ohlcv_and_keeps_database_local(tmp_path):
    path = tmp_path / "finviz.sqlite3"
    store = FinvizLocalStore(path)
    frame = pd.DataFrame({
        "Date": pd.to_datetime(["2024-01-02"]),
        "Open": [10.0], "High": [12.0], "Low": [9.0], "Close": [11.0], "Volume": [100.0],
    })
    assert store.save_ohlcv("msft", frame, "https://elite.finviz.com/export/stock?t=MSFT&p=d") == 1
    assert store.load_ohlcv("MSFT").iloc[0]["Close"] == 11.0
    with sqlite3.connect(path) as connection:
        count = connection.execute("SELECT COUNT(*) FROM ohlcv_daily").fetchone()[0]
    assert count == 1
