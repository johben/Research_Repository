from __future__ import annotations

import csv
import io
import os
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Any

import pandas as pd
import requests


SCREENER_URL = "https://elite.finviz.com/export/screener"
STOCK_EXPORT_URL = "https://elite.finviz.com/export/stock"
OHLCV_COLUMNS = ["Date", "Open", "High", "Low", "Close", "Volume"]
_DEFAULT_RATE_LIMITER = None


class FinvizError(RuntimeError):
    """Sanitized Finviz API error. Authentication values are never included."""


class FinvizTickerNotFoundError(FinvizError):
    """Raised when Finviz explicitly reports that a ticker is not recognized."""


class SlidingWindowRateLimiter:
    """Thread-safe rolling-window limiter shared by all Finviz endpoints."""

    def __init__(self, max_requests: int = 10, window_seconds: float = 5.0) -> None:
        if max_requests < 1 or window_seconds <= 0:
            raise ValueError("Rate-limit values must be positive.")
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._calls: deque[float] = deque()
        self._lock = threading.Lock()

    def wait(self) -> None:
        while True:
            with self._lock:
                now = time.monotonic()
                while self._calls and now - self._calls[0] >= self.window_seconds:
                    self._calls.popleft()
                if len(self._calls) < self.max_requests:
                    self._calls.append(now)
                    return
                delay = self.window_seconds - (now - self._calls[0])
            time.sleep(max(delay, 0.01))


@dataclass(frozen=True)
class FinvizConfig:
    token: str
    timeout_seconds: float = 30.0
    max_retries: int = 3
    screener_filters: str = "fa_div_pos,sec_technology"
    history_period: str = "d"

    @classmethod
    def from_env(cls) -> "FinvizConfig":
        token = os.getenv("FINVIZ_API_TOKEN", "").strip()
        if not token:
            raise FinvizError("FINVIZ_API_TOKEN is not configured.")
        timeout = float(os.getenv("FINVIZ_TIMEOUT_SECONDS", "30"))
        retries = int(os.getenv("FINVIZ_MAX_RETRIES", "3"))
        if timeout <= 0 or retries < 0:
            raise ValueError("Finviz timeout must be positive and retries non-negative.")
        return cls(
            token=token,
            timeout_seconds=timeout,
            max_retries=retries,
            screener_filters=os.getenv("FINVIZ_SCREENER_FILTERS", "fa_div_pos,sec_technology"),
            history_period=os.getenv("FINVIZ_HISTORY_PERIOD", "d"),
        )


class FinvizClient:
    """Small authenticated CSV client. Never logs or exposes the auth parameter."""

    def __init__(
        self,
        config: FinvizConfig,
        session: requests.Session | None = None,
        limiter: SlidingWindowRateLimiter | None = None,
    ) -> None:
        self.config = config
        self.session = session or requests.Session()
        global _DEFAULT_RATE_LIMITER
        if limiter is not None:
            self.limiter = limiter
        else:
            if _DEFAULT_RATE_LIMITER is None:
                _DEFAULT_RATE_LIMITER = SlidingWindowRateLimiter()
            self.limiter = _DEFAULT_RATE_LIMITER

    def _get_csv(self, endpoint: str, params: dict[str, str]) -> str:
        request_params = {**params, "auth": self.config.token}
        for attempt in range(self.config.max_retries + 1):
            self.limiter.wait()
            try:
                response = self.session.get(
                    endpoint, params=request_params, timeout=self.config.timeout_seconds
                )
            except requests.RequestException:
                raise FinvizError("Finviz request failed; details suppressed to protect credentials.") from None

            if response.status_code == 429:
                if attempt >= self.config.max_retries:
                    raise FinvizError("Finviz rate limit persisted after retries.")
                retry_after = response.headers.get("Retry-After", "5")
                try:
                    delay = max(float(retry_after), 0.0)
                except ValueError:
                    delay = 5.0
                time.sleep(delay)
                continue
            if response.status_code >= 500 and attempt < self.config.max_retries:
                time.sleep(min(2 ** attempt, 8))
                continue
            if response.status_code != 200:
                if (
                    response.status_code == 400
                    and response.text.strip().casefold() == "ticker not found."
                ):
                    raise FinvizTickerNotFoundError(
                        "Finviz does not recognize the requested ticker."
                    )
                raise FinvizError(f"Finviz returned HTTP {response.status_code}.")
            content_type = response.headers.get("Content-Type", "").lower()
            body = response.text.strip()
            if "text/csv" not in content_type and not body:
                raise FinvizError("Finviz returned an empty or non-CSV response.")
            if "<html" in body[:500].lower():
                raise FinvizError("Finviz returned HTML instead of CSV; verify account access.")
            return body
        raise FinvizError("Finviz request failed after retries.")

    @staticmethod
    def _parse_csv(body: str) -> pd.DataFrame:
        try:
            reader = csv.DictReader(io.StringIO(body))
            if not reader.fieldnames:
                raise FinvizError("Finviz CSV has no header row.")
            return pd.DataFrame(list(reader), columns=reader.fieldnames)
        except csv.Error:
            raise FinvizError("Finviz returned malformed CSV.") from None

    def fetch_screener(self, filters: str | None = None, view: str = "111") -> pd.DataFrame:
        body = self._get_csv(
            SCREENER_URL,
            {
                "type": "stocks",
                "v": view,
                "f": filters if filters is not None else self.config.screener_filters,
            },
        )
        frame = self._parse_csv(body)
        if "Ticker" not in frame.columns:
            raise FinvizError("Screener export is missing the Ticker column.")
        frame["Ticker"] = frame["Ticker"].astype("string").str.strip().str.upper()
        return frame[frame["Ticker"].notna() & frame["Ticker"].ne("")].reset_index(drop=True)

    def fetch_ohlcv(self, ticker: str, period: str | None = None) -> pd.DataFrame:
        symbol = ticker.strip().upper()
        if not symbol or not symbol.replace(".", "").replace("-", "").isalnum():
            raise ValueError("Ticker contains unsupported characters.")
        body = self._get_csv(
            STOCK_EXPORT_URL,
            {"t": symbol, "p": period or self.config.history_period},
        )
        frame = self._parse_csv(body)
        missing = [column for column in OHLCV_COLUMNS if column not in frame.columns]
        if missing:
            raise FinvizError(f"Historical export is missing columns: {', '.join(missing)}")
        frame = frame[OHLCV_COLUMNS].copy()
        frame["Date"] = pd.to_datetime(frame["Date"], format="%m/%d/%Y", errors="coerce")
        for column in ["Open", "High", "Low", "Close", "Volume"]:
            frame[column] = pd.to_numeric(frame[column].astype("string").str.replace(",", "", regex=False), errors="coerce")
        if frame[OHLCV_COLUMNS].isna().any().any():
            raise FinvizError(f"Historical export for {symbol} contains invalid or missing OHLCV values.")
        frame = frame.sort_values("Date").drop_duplicates("Date", keep="last").reset_index(drop=True)
        invalid = (
            frame[["Open", "High", "Low", "Close"]].le(0).any(axis=1)
            | frame["Volume"].lt(0)
            | frame["High"].lt(frame[["Open", "Low", "Close"]].max(axis=1))
            | frame["Low"].gt(frame[["Open", "High", "Close"]].min(axis=1))
        )
        if invalid.any():
            raise FinvizError(f"Historical export for {symbol} failed OHLCV integrity checks.")
        return frame
