from __future__ import annotations

import pandas as pd


def build_technical_scanner(metrics: pd.DataFrame) -> pd.DataFrame:
    """Classify the latest observation without treating missing inputs as bearish."""
    if metrics.empty:
        return pd.DataFrame()
    frame = metrics.copy()
    for column in ["Price USD", "SMA 50 USD", "SMA 200 USD", "EMA 8 USD", "EMA 21 USD", "RSI 14", "Relative Volume", "ATR 14 USD"]:
        if column in frame:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")

    def classify(row: pd.Series) -> str:
        price, sma50, sma200 = row.get("Price USD"), row.get("SMA 50 USD"), row.get("SMA 200 USD")
        ema8, ema21 = row.get("EMA 8 USD"), row.get("EMA 21 USD")
        if pd.isna(price) or pd.isna(sma200):
            return "Insufficient Data"
        above200 = price > sma200
        above50 = pd.notna(sma50) and price > sma50
        ema_bull = pd.notna(ema8) and pd.notna(ema21) and ema8 > ema21
        if above200 and above50 and ema_bull:
            return "Bullish"
        if above200 and (not above50 or not ema_bull):
            return "Recovery"
        if not above200 and pd.notna(sma50) and price > sma50:
            return "Weakening"
        if not above200 and pd.notna(sma50) and price <= sma50:
            return "Bearish"
        return "Mixed"

    frame["Trend State"] = frame.apply(classify, axis=1)
    frame["Above SMA 200"] = frame.apply(
        lambda row: pd.NA if pd.isna(row.get("Price USD")) or pd.isna(row.get("SMA 200 USD"))
        else bool(row["Price USD"] > row["SMA 200 USD"]), axis=1
    )
    frame["Distance SMA 200 %"] = (
        (frame["Price USD"] / frame["SMA 200 USD"] - 1) * 100
    ).where(frame["SMA 200 USD"].notna() & frame["Price USD"].notna())
    frame["EMA Bullish"] = frame.apply(
        lambda row: pd.NA if pd.isna(row.get("EMA 8 USD")) or pd.isna(row.get("EMA 21 USD"))
        else bool(row["EMA 8 USD"] > row["EMA 21 USD"]), axis=1
    )
    return frame.sort_values(["Trend State", "Ticker"]).reset_index(drop=True)


def filter_scanner(
    frame: pd.DataFrame,
    tickers: list[str] | None = None,
    states: list[str] | None = None,
    above_sma200: str = "All",
    min_relative_volume: float = 0.0,
) -> pd.DataFrame:
    result = frame.copy()
    if tickers:
        result = result[result["Ticker"].isin(tickers)]
    if states:
        result = result[result["Trend State"].isin(states)]
    if above_sma200 == "Above":
        result = result[result["Above SMA 200"].eq(True)]
    elif above_sma200 == "Below":
        result = result[result["Above SMA 200"].eq(False)]
    if min_relative_volume > 0:
        result = result[pd.to_numeric(result["Relative Volume"], errors="coerce") >= min_relative_volume]
    return result.reset_index(drop=True)
