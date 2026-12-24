from __future__ import annotations

import pandas as pd
import pytest

from services.finviz_bulk_ingestion import (
    FinvizBulkIngestion,
    UniverseIngestionError,
    load_universe_tickers,
)
from services.finviz_store import FinvizLocalStore


def test_load_universe_tickers_normalizes_and_validates_count(tmp_path):
    path = tmp_path / "universe.csv"
    path.write_text("Ticker,Company\nmsft,Microsoft\nnvda,NVIDIA\n", encoding="utf-8")

    assert load_universe_tickers(path, expected_count=2) == ["MSFT", "NVDA"]


def test_load_universe_tickers_rejects_duplicate_symbols(tmp_path):
    path = tmp_path / "universe.csv"
    path.write_text("Ticker\nMSFT\nmsft\n", encoding="utf-8")

    with pytest.raises(UniverseIngestionError, match="duplicate"):
        load_universe_tickers(path, expected_count=None)


def test_load_universe_tickers_rejects_wrong_universe_size(tmp_path):
    path = tmp_path / "universe.csv"
    path.write_text("Ticker\nMSFT\n", encoding="utf-8")

    with pytest.raises(UniverseIngestionError, match="Expected 100"):
        load_universe_tickers(path)


class FakePipeline:
    def __init__(self, store: FinvizLocalStore, failures: int = 0) -> None:
        self.store = store
        self.failures = failures
        self.calls: list[str] = []

    def refresh_ticker(self, ticker: str) -> dict[str, object]:
        self.calls.append(ticker)
        if self.failures:
            self.failures -= 1
            raise RuntimeError("simulated provider failure")

        frame = pd.DataFrame(
            {
                "Date": pd.to_datetime(["2026-12-22", "2026-12-23"]),
                "Open": [10.0, 11.0],
                "High": [12.0, 13.0],
                "Low": [9.0, 10.0],
                "Close": [11.0, 12.0],
                "Volume": [1000.0, 1100.0],
            }
        )
        self.store.save_ohlcv(ticker, frame, "test")
        return {
            "ticker": ticker,
            "history_rows": len(frame),
            "metrics": {"Price As Of": "2026-12-23"},
        }


def test_ingestion_skips_successful_symbols_after_resume(tmp_path):
    store = FinvizLocalStore(tmp_path / "market.sqlite3")
    pipeline = FakePipeline(store)
    ingestion = FinvizBulkIngestion(pipeline, store.db_path)

    first = ingestion.run(["msft", "nvda"])
    second = ingestion.run(["MSFT", "NVDA"])

    assert [item["status"] for item in first] == ["success", "success"]
    assert [item["status"] for item in second] == ["skipped", "skipped"]
    assert pipeline.calls == ["MSFT", "NVDA"]
    assert ingestion.summary() == {"running": 0, "success": 2, "failed": 0}


def test_ingestion_retries_failed_symbols_only_when_requested(tmp_path):
    store = FinvizLocalStore(tmp_path / "market.sqlite3")
    pipeline = FakePipeline(store, failures=1)
    ingestion = FinvizBulkIngestion(pipeline, store.db_path)

    first = ingestion.run(["MSFT"])
    skipped = ingestion.run(["MSFT"])
    retried = ingestion.run(["MSFT"], retry_failed=True)

    assert first[0]["status"] == "failed"
    assert skipped[0]["status"] == "skipped"
    assert retried[0]["status"] == "success"
    assert pipeline.calls == ["MSFT", "MSFT"]
    assert ingestion.checkpoint("MSFT")["attempts"] == 2


def test_ingestion_limit_and_force_refresh(tmp_path):
    store = FinvizLocalStore(tmp_path / "market.sqlite3")
    pipeline = FakePipeline(store)
    ingestion = FinvizBulkIngestion(pipeline, store.db_path)

    first = ingestion.run(["MSFT", "NVDA"], limit=1)
    forced = ingestion.run(["MSFT"], force=True)

    assert len(first) == 1
    assert first[0]["ticker"] == "MSFT"
    assert forced[0]["status"] == "success"
    assert pipeline.calls == ["MSFT", "MSFT"]
    assert ingestion.checkpoint("MSFT")["attempts"] == 2
