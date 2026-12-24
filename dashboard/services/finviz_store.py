from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd


DEFAULT_DB_PATH = Path(os.getenv("FINVIZ_DB_PATH", str(Path.home() / ".local" / "share" / "next10bagger" / "finviz_market_data.sqlite3"))).expanduser()


class FinvizLocalStore:
    """Local-only SQLite persistence; database is outside the Git working tree by default."""

    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path).expanduser()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS screener_snapshots (
                    captured_at TEXT NOT NULL,
                    ticker TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    PRIMARY KEY (captured_at, ticker)
                );
                CREATE TABLE IF NOT EXISTS ohlcv_daily (
                    ticker TEXT NOT NULL,
                    trade_date TEXT NOT NULL,
                    open REAL NOT NULL,
                    high REAL NOT NULL,
                    low REAL NOT NULL,
                    close REAL NOT NULL,
                    volume REAL NOT NULL,
                    source TEXT NOT NULL,
                    PRIMARY KEY (ticker, trade_date)
                );
                CREATE TABLE IF NOT EXISTS technical_metrics (
                    ticker TEXT NOT NULL,
                    price_as_of TEXT NOT NULL,
                    metrics_json TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    source_type TEXT NOT NULL,
                    PRIMARY KEY (ticker, price_as_of)
                );
                """
            )

    def save_screener(self, frame: pd.DataFrame, captured_at: str) -> int:
        if "Ticker" not in frame.columns:
            raise ValueError("Screener frame must contain Ticker.")
        rows = [
            (captured_at, str(row["Ticker"]).upper(), json.dumps(row.to_dict(), default=str))
            for _, row in frame.iterrows()
        ]
        with self._connect() as connection:
            connection.executemany(
                "INSERT OR REPLACE INTO screener_snapshots VALUES (?, ?, ?)", rows
            )
        return len(rows)

    def save_ohlcv(self, ticker: str, frame: pd.DataFrame, source: str) -> int:
        symbol = ticker.strip().upper()
        rows = [
            (
                symbol, pd.Timestamp(row.Date).date().isoformat(),
                float(row.Open), float(row.High), float(row.Low),
                float(row.Close), float(row.Volume), source,
            )
            for row in frame.itertuples(index=False)
        ]
        with self._connect() as connection:
            connection.executemany(
                """INSERT OR REPLACE INTO ohlcv_daily
                (ticker, trade_date, open, high, low, close, volume, source)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                rows,
            )
        return len(rows)

    def save_metrics(
        self, ticker: str, metrics: dict[str, Any], source_url: str, source_type: str = "finviz_ohlcv"
    ) -> None:
        payload = json.dumps(metrics, sort_keys=True)
        with self._connect() as connection:
            connection.execute(
                """INSERT OR REPLACE INTO technical_metrics
                (ticker, price_as_of, metrics_json, source_url, source_type)
                VALUES (?, ?, ?, ?, ?)""",
                (ticker.upper(), metrics["Price As Of"], payload, source_url, source_type),
            )

    def load_ohlcv(self, ticker: str) -> pd.DataFrame:
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT trade_date AS Date, open AS Open, high AS High, low AS Low,
                close AS Close, volume AS Volume FROM ohlcv_daily
                WHERE ticker = ? ORDER BY trade_date""",
                (ticker.upper(),),
            ).fetchall()
        return pd.DataFrame(rows, columns=["Date", "Open", "High", "Low", "Close", "Volume"])

    def load_ohlcv_universe(self, tickers: list[str] | None = None) -> pd.DataFrame:
        """Load locally stored daily OHLCV for one or more symbols."""
        query = "SELECT ticker AS Ticker, trade_date AS Date, open AS Open, high AS High, low AS Low, close AS Close, volume AS Volume FROM ohlcv_daily"
        params: tuple[object, ...] = ()
        if tickers is not None:
            symbols = list(dict.fromkeys(str(ticker).strip().upper() for ticker in tickers))
            if not symbols:
                return pd.DataFrame(columns=["Ticker", "Date", "Open", "High", "Low", "Close", "Volume"])
            placeholders = ",".join("?" for _ in symbols)
            query += f" WHERE ticker IN ({placeholders})"
            params = tuple(symbols)
        query += " ORDER BY ticker, trade_date"
        with self._connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return pd.DataFrame.from_records(
            [dict(row) for row in rows],
            columns=["Ticker", "Date", "Open", "High", "Low", "Close", "Volume"],
        )

    def load_ohlcv_universe(self, tickers: list[str] | None = None) -> pd.DataFrame:
        """Load locally stored daily OHLCV for one or more symbols."""
        query = "SELECT ticker AS Ticker, trade_date AS Date, open AS Open, high AS High, low AS Low, close AS Close, volume AS Volume FROM ohlcv_daily"
        params: tuple[object, ...] = ()
        if tickers is not None:
            symbols = list(dict.fromkeys(str(ticker).strip().upper() for ticker in tickers))
            if not symbols:
                return pd.DataFrame(columns=["Ticker", "Date", "Open", "High", "Low", "Close", "Volume"])
            placeholders = ",".join("?" for _ in symbols)
            query += f" WHERE ticker IN ({placeholders})"
            params = tuple(symbols)
        query += " ORDER BY ticker, trade_date"
        with self._connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return pd.DataFrame.from_records(
            [dict(row) for row in rows],
            columns=["Ticker", "Date", "Open", "High", "Low", "Close", "Volume"],
        )

    def load_technical_metrics(self, tickers: list[str] | None = None) -> pd.DataFrame:
        """Load locally calculated, source-attributed technical observations."""
        query = (
            "SELECT ticker, price_as_of, metrics_json, source_url, source_type "
            "FROM technical_metrics"
        )
        params: tuple[object, ...] = ()
        if tickers is not None:
            symbols = list(dict.fromkeys(str(ticker).strip().upper() for ticker in tickers))
            if not symbols:
                return pd.DataFrame()
            placeholders = ",".join("?" for _ in symbols)
            query += f" WHERE ticker IN ({placeholders})"
            params = tuple(symbols)
        query += " ORDER BY ticker, price_as_of"
        with self._connect() as connection:
            rows = connection.execute(query, params).fetchall()

        records = []
        for row in rows:
            metrics = json.loads(row["metrics_json"])
            records.append({
                "Ticker": str(row["ticker"]).upper(),
                **metrics,
                "Technical Source URL": row["source_url"],
                "Technical Source Type": row["source_type"],
                "Verified At": row["price_as_of"],
            })
        return pd.DataFrame(records)
