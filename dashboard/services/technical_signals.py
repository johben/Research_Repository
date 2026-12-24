from __future__ import annotations

import pandas as pd

from services.finviz_indicators import _wilder_average


def detect_unusual_activity(
    history: pd.DataFrame, lookback_sessions: int = 20
) -> pd.DataFrame:
    """Find recent, rule-based technical events from locally stored daily OHLCV."""
    columns = [
        "Ticker",
        "Date",
        "Signal",
        "Detail",
        "Close",
        "Relative Volume",
        "ATR %",
    ]
    if history.empty:
        return pd.DataFrame(columns=columns)
    events: list[dict] = []
    for ticker, raw in history.groupby("Ticker"):
        data = raw.sort_values("Date").copy()
        close = pd.to_numeric(data["Close"], errors="coerce")
        volume = pd.to_numeric(data["Volume"], errors="coerce")
        high = pd.to_numeric(data["High"], errors="coerce")
        low = pd.to_numeric(data["Low"], errors="coerce")
        sma200 = close.rolling(200, min_periods=200).mean()
        ema8 = close.ewm(span=8, adjust=False, min_periods=8).mean()
        ema21 = close.ewm(span=21, adjust=False, min_periods=21).mean()
        prior_volume = volume.shift(1).rolling(20, min_periods=20).mean()
        relative_volume = volume / prior_volume.replace(0, float("nan"))
        previous_close = close.shift(1)
        true_range = pd.concat(
            [(high - low), (high - previous_close).abs(), (low - previous_close).abs()],
            axis=1,
        ).max(axis=1)
        atr = _wilder_average(true_range, period=14)
        atr_pct = atr / close.replace(0, float("nan")) * 100
        atr_baseline = atr_pct.shift(1).rolling(20, min_periods=20).median()

        start = max(1, len(data) - lookback_sessions)
        for i in range(start, len(data)):
            date_value = pd.Timestamp(data.iloc[i]["Date"]).date().isoformat()
            common = {
                "Ticker": ticker,
                "Date": date_value,
                "Close": float(close.iloc[i]) if pd.notna(close.iloc[i]) else None,
                "Relative Volume": float(relative_volume.iloc[i])
                if pd.notna(relative_volume.iloc[i])
                else None,
                "ATR %": float(atr_pct.iloc[i]) if pd.notna(atr_pct.iloc[i]) else None,
            }
            if pd.notna(sma200.iloc[i]) and pd.notna(sma200.iloc[i - 1]):
                if (
                    close.iloc[i] > sma200.iloc[i]
                    and close.iloc[i - 1] <= sma200.iloc[i - 1]
                ):
                    events.append(
                        {
                            **common,
                            "Signal": "SMA 200 Bullish Cross",
                            "Detail": "Close crossed above the 200-session SMA.",
                        }
                    )
                elif (
                    close.iloc[i] < sma200.iloc[i]
                    and close.iloc[i - 1] >= sma200.iloc[i - 1]
                ):
                    events.append(
                        {
                            **common,
                            "Signal": "SMA 200 Bearish Cross",
                            "Detail": "Close crossed below the 200-session SMA.",
                        }
                    )
            if (
                pd.notna(ema8.iloc[i])
                and pd.notna(ema21.iloc[i])
                and pd.notna(ema8.iloc[i - 1])
                and pd.notna(ema21.iloc[i - 1])
            ):
                if (
                    ema8.iloc[i] > ema21.iloc[i]
                    and ema8.iloc[i - 1] <= ema21.iloc[i - 1]
                ):
                    events.append(
                        {
                            **common,
                            "Signal": "EMA 8/21 Bullish Cross",
                            "Detail": "EMA 8 crossed above EMA 21.",
                        }
                    )
                elif (
                    ema8.iloc[i] < ema21.iloc[i]
                    and ema8.iloc[i - 1] >= ema21.iloc[i - 1]
                ):
                    events.append(
                        {
                            **common,
                            "Signal": "EMA 8/21 Bearish Cross",
                            "Detail": "EMA 8 crossed below EMA 21.",
                        }
                    )
            if pd.notna(relative_volume.iloc[i]) and relative_volume.iloc[i] >= 2:
                events.append(
                    {
                        **common,
                        "Signal": "Unusual Volume",
                        "Detail": f"Volume is {relative_volume.iloc[i]:.2f}x the prior 20-session average.",
                    }
                )
            if (
                pd.notna(atr_baseline.iloc[i])
                and atr_baseline.iloc[i] > 0
                and pd.notna(atr_pct.iloc[i])
                and atr_pct.iloc[i] >= 1.5 * atr_baseline.iloc[i]
            ):
                events.append(
                    {
                        **common,
                        "Signal": "Volatility Expansion",
                        "Detail": "ATR percentage is at least 1.5x its prior 20-session median.",
                    }
                )
    if not events:
        return pd.DataFrame(columns=columns)
    return (
        pd.DataFrame(events, columns=columns)
        .sort_values(["Date", "Ticker"], ascending=[False, True])
        .reset_index(drop=True)
    )
