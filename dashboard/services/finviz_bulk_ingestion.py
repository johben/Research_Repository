from __future__ import annotations

import csv
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable

from services.finviz_client import FinvizTickerNotFoundError
from services.finviz_pipeline import FinvizPipeline


class UniverseIngestionError(ValueError):
    """Raised when the canonical ticker universe is invalid."""


def load_universe_tickers(path: str | Path, expected_count: int | None = 100) -> list[str]:
    """Load and validate the canonical ticker list without changing its source file."""
    source = Path(path)
    if not source.is_file():
        raise UniverseIngestionError(f"Universe file not found: {source}")

    with source.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or "Ticker" not in reader.fieldnames:
            raise UniverseIngestionError("Universe CSV must contain a Ticker column.")
        tickers = [
            (row.get("Ticker") or "").strip().upper()
            for row in reader
            if (row.get("Ticker") or "").strip()
        ]

    if not tickers:
        raise UniverseIngestionError("Universe CSV contains no ticker symbols.")
    if len(tickers) != len(set(tickers)):
        duplicates = sorted({ticker for ticker in tickers if tickers.count(ticker) > 1})
        raise UniverseIngestionError(f"Universe CSV contains duplicate tickers: {', '.join(duplicates)}")
    invalid = [ticker for ticker in tickers if not ticker.replace(".", "").replace("-", "").isalnum()]
    if invalid:
        raise UniverseIngestionError(f"Universe CSV contains invalid ticker symbols: {', '.join(invalid)}")
    if expected_count is not None and len(tickers) != expected_count:
        raise UniverseIngestionError(
            f"Expected {expected_count} unique tickers; found {len(tickers)}."
        )
    return tickers


class FinvizBulkIngestion:
    """Sequential, checkpointed universe ingestion backed by the existing local SQLite DB."""

    def __init__(self, pipeline: FinvizPipeline, db_path: str | Path) -> None:
        self.pipeline = pipeline
        self.db_path = Path(db_path).expanduser()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=30)
        connection.row_factory = sqlite3.Row
        return connection

    @staticmethod
    def _checkpoint_table_sql(table_name: str = "ingestion_checkpoints") -> str:
        return f"""
            CREATE TABLE {table_name} (
                ticker TEXT PRIMARY KEY,
                status TEXT NOT NULL CHECK(status IN ('running', 'success', 'failed', 'unavailable')),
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

    def _initialize(self) -> None:
        with self._connect() as connection:
            existing = connection.execute(
                "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'ingestion_checkpoints'"
            ).fetchone()
            if existing is None:
                connection.execute(self._checkpoint_table_sql())
                return

            schema_sql = str(existing["sql"] or "").casefold()
            if "'unavailable'" in schema_sql:
                return

            # Rebuild only the checkpoint table; preserve all existing rows and metadata.
            connection.execute(self._checkpoint_table_sql("ingestion_checkpoints_new"))
            connection.execute(
                """
                INSERT INTO ingestion_checkpoints_new
                    (ticker, status, attempts, started_at, completed_at, history_rows,
                     first_date, last_date, error_type, error_message)
                SELECT ticker, status, attempts, started_at, completed_at, history_rows,
                       first_date, last_date, error_type, error_message
                FROM ingestion_checkpoints
                """
            )
            connection.execute("DROP TABLE ingestion_checkpoints")
            connection.execute(
                "ALTER TABLE ingestion_checkpoints_new RENAME TO ingestion_checkpoints"
            )

    def checkpoint(self, ticker: str) -> dict[str, object] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM ingestion_checkpoints WHERE ticker = ?", (ticker.upper(),)
            ).fetchone()
        return dict(row) if row else None

    def _mark_running(self, ticker: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO ingestion_checkpoints
                    (ticker, status, attempts, started_at, completed_at, history_rows,
                     first_date, last_date, error_type, error_message)
                VALUES (?, 'running', 1, ?, NULL, NULL, NULL, NULL, NULL, NULL)
                ON CONFLICT(ticker) DO UPDATE SET
                    status = 'running',
                    attempts = ingestion_checkpoints.attempts + 1,
                    started_at = excluded.started_at,
                    completed_at = NULL,
                    error_type = NULL,
                    error_message = NULL
                """,
                (ticker.upper(), now),
            )

    def _mark_success(self, ticker: str, result: dict[str, object]) -> None:
        metrics = result["metrics"]
        history_rows = int(result["history_rows"])
        first_date = str(result["first_date"])
        last_date = str(metrics["Price As Of"])
        if history_rows < 1 or not last_date:
            raise ValueError("Provider returned no usable historical observations.")
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE ingestion_checkpoints
                SET status = 'success', completed_at = ?, history_rows = ?,
                    first_date = ?, last_date = ?, error_type = NULL, error_message = NULL
                WHERE ticker = ?
                """,
                (datetime.now(timezone.utc).isoformat(), history_rows, first_date, last_date, ticker.upper()),
            )

    def _mark_failed(self, ticker: str, error: Exception) -> None:
        # Store only exception type and a generic message; never persist request details.
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE ingestion_checkpoints
                SET status = 'failed', completed_at = ?, error_type = ?,
                    error_message = 'See local execution output; details intentionally suppressed.'
                WHERE ticker = ?
                """,
                (datetime.now(timezone.utc).isoformat(), type(error).__name__, ticker.upper()),
            )

    def _mark_unavailable(self, ticker: str, error: Exception) -> None:
        # Do not persist the provider response body or request details.
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE ingestion_checkpoints
                SET status = 'unavailable', completed_at = ?, error_type = ?,
                    error_message = 'Provider does not recognize this ticker.'
                WHERE ticker = ?
                """,
                (datetime.now(timezone.utc).isoformat(), type(error).__name__, ticker.upper()),
            )

    def run(
        self,
        tickers: Iterable[str],
        *,
        retry_failed: bool = False,
        retry_unavailable: bool = False,
        force: bool = False,
        limit: int | None = None,
        on_result: Callable[[dict[str, object]], None] | None = None,
    ) -> list[dict[str, object]]:
        """Ingest symbols sequentially. Successful symbols are skipped on resumed runs."""
        symbols = list(dict.fromkeys(str(item).strip().upper() for item in tickers if str(item).strip()))
        if limit is not None:
            if limit < 1:
                raise ValueError("Limit must be positive.")
            symbols = symbols[:limit]

        results: list[dict[str, object]] = []
        for ticker in symbols:
            prior = self.checkpoint(ticker)
            if prior and prior["status"] == "success" and not force:
                result = {"ticker": ticker, "status": "skipped", "reason": "already_successful"}
                results.append(result)
                if on_result:
                    on_result(result)
                continue
            if prior and prior["status"] == "failed" and not (retry_failed or force):
                result = {"ticker": ticker, "status": "skipped", "reason": "previous_failure"}
                results.append(result)
                if on_result:
                    on_result(result)
                continue
            if prior and prior["status"] == "unavailable" and not (retry_unavailable or force):
                result = {"ticker": ticker, "status": "skipped", "reason": "previously_unavailable"}
                results.append(result)
                if on_result:
                    on_result(result)
                continue

            self._mark_running(ticker)
            try:
                refreshed = self.pipeline.refresh_ticker(ticker)
                history = self.pipeline.store.load_ohlcv(ticker)
                if history.empty:
                    raise ValueError("No OHLCV observations were persisted.")
                result = {
                    "ticker": ticker,
                    "history_rows": int(refreshed["history_rows"]),
                    "first_date": str(history.iloc[0]["Date"]),
                    "metrics": refreshed["metrics"],
                }
                self._mark_success(ticker, result)
                outcome = {"ticker": ticker, "status": "success", "history_rows": result["history_rows"]}
            except FinvizTickerNotFoundError as exc:
                self._mark_unavailable(ticker, exc)
                outcome = {"ticker": ticker, "status": "unavailable", "error_type": type(exc).__name__}
            except Exception as exc:
                self._mark_failed(ticker, exc)
                outcome = {"ticker": ticker, "status": "failed", "error_type": type(exc).__name__}
            results.append(outcome)
            if on_result:
                on_result(outcome)
        return results

    def summary(self) -> dict[str, int]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT status, COUNT(*) AS total FROM ingestion_checkpoints GROUP BY status"
            ).fetchall()
        counts = {"running": 0, "success": 0, "failed": 0, "unavailable": 0}
        counts.update({str(row["status"]): int(row["total"]) for row in rows})
        return counts
