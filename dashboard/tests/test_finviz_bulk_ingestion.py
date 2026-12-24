from __future__ import annotations

import sqlite3

import pandas as pd
import pytest

from services.finviz_client import FinvizTickerNotFoundError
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
    assert ingestion.summary() == {"running": 0, "success": 2, "failed": 0, "unavailable": 0}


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



def test_existing_checkpoint_table_migrates_without_losing_rows(tmp_path):
    path = tmp_path / "market.sqlite3"
    with sqlite3.connect(path) as connection:
        connection.execute(
            """
            CREATE TABLE ingestion_checkpoints (
                ticker TEXT PRIMARY KEY,
                status TEXT NOT NULL CHECK(status IN ('running', 'success', 'failed')),
                attempts INTEGER NOT NULL DEFAULT 0,
                started_at TEXT NOT NULL,
                completed_at TEXT,
                history_rows INTEGER,
                first_date TEXT,
                last_date TEXT,
                error_type TEXT,
                error_message TEXT
            )
            """
        )
        connection.execute(
            """
            INSERT INTO ingestion_checkpoints
                (ticker, status, attempts, started_at, history_rows, first_date, last_date)
            VALUES ('MSFT', 'success', 2, '2026-12-24T00:00:00+00:00', 100, '2020-01-01', '2026-12-24')
            """
        )
        connection.execute(
            """
            INSERT INTO ingestion_checkpoints
                (ticker, status, attempts, started_at, error_type)
            VALUES ('VRME', 'failed', 1, '2026-12-24T00:00:00+00:00', 'FinvizError')
            """
        )

    store = FinvizLocalStore(path)
    ingestion = FinvizBulkIngestion(FakePipeline(store), path)

    assert ingestion.checkpoint("MSFT")["status"] == "success"
    assert ingestion.checkpoint("MSFT")["attempts"] == 2
    assert ingestion.checkpoint("MSFT")["history_rows"] == 100
    assert ingestion.checkpoint("VRME")["status"] == "failed"
    assert ingestion.summary() == {"running": 0, "success": 1, "failed": 1, "unavailable": 0}


def test_unavailable_symbols_are_checkpointed_and_skipped_until_requested(tmp_path):
    store = FinvizLocalStore(tmp_path / "market.sqlite3")
    pipeline = FakePipeline(store)
    pipeline.refresh_ticker = lambda ticker: (_ for _ in ()).throw(
        FinvizTickerNotFoundError("Finviz does not recognize the requested ticker.")
    )
    ingestion = FinvizBulkIngestion(pipeline, store.db_path)

    first = ingestion.run(["VRME"])
    skipped = ingestion.run(["VRME"])
    retried = ingestion.run(["VRME"], retry_unavailable=True)

    assert first[0]["status"] == "unavailable"
    assert skipped[0]["reason"] == "previously_unavailable"
    assert retried[0]["status"] == "unavailable"
    assert ingestion.checkpoint("VRME")["attempts"] == 2
    assert ingestion.summary() == {"running": 0, "success": 0, "failed": 0, "unavailable": 1}


def test_force_retries_unavailable_symbols(tmp_path):
    store = FinvizLocalStore(tmp_path / "market.sqlite3")
    pipeline = FakePipeline(store)
    pipeline.refresh_ticker = lambda ticker: (_ for _ in ()).throw(
        FinvizTickerNotFoundError("Finviz does not recognize the requested ticker.")
    )
    ingestion = FinvizBulkIngestion(pipeline, store.db_path)

    ingestion.run(["AXDX"])
    forced = ingestion.run(["AXDX"], force=True)

    assert forced[0]["status"] == "unavailable"
    assert ingestion.checkpoint("AXDX")["attempts"] == 2
