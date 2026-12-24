from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable

from services.finviz_client import FinvizClient, SCREENER_URL, STOCK_EXPORT_URL
from services.finviz_indicators import calculate_technical_metrics
from services.finviz_store import FinvizLocalStore


class FinvizPipeline:
    """Explicit, sequential Finviz ingestion pipeline. It never writes repository CSV files."""

    def __init__(self, client: FinvizClient, store: FinvizLocalStore) -> None:
        self.client = client
        self.store = store

    def refresh_screener(self, filters: str | None = None) -> list[str]:
        captured_at = datetime.now(timezone.utc).isoformat()
        frame = self.client.fetch_screener(filters=filters)
        self.store.save_screener(frame, captured_at)
        return frame["Ticker"].dropna().astype(str).str.upper().drop_duplicates().tolist()

    def refresh_ticker(self, ticker: str) -> dict[str, object]:
        symbol = ticker.strip().upper()
        history = self.client.fetch_ohlcv(symbol)
        source_url = f"{STOCK_EXPORT_URL}?t={symbol}&p={self.client.config.history_period}"
        self.store.save_ohlcv(symbol, history, source_url)
        metrics = calculate_technical_metrics(history)
        self.store.save_metrics(symbol, metrics, source_url)
        return {"ticker": symbol, "history_rows": len(history), "metrics": metrics}

    def refresh_universe(self, tickers: Iterable[str]) -> list[dict[str, object]]:
        """Refresh sequentially to respect the account-wide Finviz rate limit."""
        results: list[dict[str, object]] = []
        for ticker in dict.fromkeys(str(item).strip().upper() for item in tickers if str(item).strip()):
            try:
                results.append(self.refresh_ticker(ticker))
            except Exception as exc:
                # Keep a per-symbol failure isolated; exception messages are sanitized by client.
                results.append({"ticker": ticker, "error": str(exc)})
        return results
