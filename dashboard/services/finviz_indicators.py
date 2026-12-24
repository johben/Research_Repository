from __future__ import annotations

import pandas as pd


def _wilder_average(series: pd.Series, period: int) -> pd.Series:
    """Calculate Wilder's smoothed average with an SMA seed."""
    if period <= 0:
        raise ValueError("Period must be positive.")

    result = pd.Series(float("nan"), index=series.index, dtype=float)
    seed: list[float] = []
    average: float | None = None

    for position, value in enumerate(series):
        if pd.isna(value):
            continue

        current = float(value)

        if average is None:
            seed.append(current)

            if len(seed) == period:
                average = sum(seed) / period
                result.iloc[position] = average
        else:
            average = ((period - 1) * average + current) / period
            result.iloc[position] = average

    return result


def _calculate_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Calculate RSI using classic Wilder initialization."""
    delta = close.diff()
    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)

    avg_gain = _wilder_average(gains, period)
    avg_loss = _wilder_average(losses, period)

    rs = avg_gain / avg_loss.replace(0, float("nan"))
    rsi = 100 - (100 / (1 + rs))

    rsi = rsi.mask((avg_loss == 0) & (avg_gain > 0), 100)
    rsi = rsi.mask((avg_loss == 0) & (avg_gain == 0), 50)

    return rsi


def calculate_technical_metrics(
    ohlcv: pd.DataFrame,
) -> dict[str, float | str | None]:
    """Calculate technical metrics from daily OHLCV observations."""
    required = {"Date", "Open", "High", "Low", "Close", "Volume"}
    missing = required.difference(ohlcv.columns)

    if missing:
        raise ValueError(f"OHLCV data is missing columns: {', '.join(sorted(missing))}")

    if ohlcv.empty:
        raise ValueError("Cannot calculate indicators from an empty OHLCV frame.")

    data = (
        ohlcv.copy().sort_values("Date").drop_duplicates("Date").reset_index(drop=True)
    )

    for column in ["Open", "High", "Low", "Close", "Volume"]:
        data[column] = pd.to_numeric(data[column], errors="coerce")

    if data[["High", "Low", "Close", "Volume"]].isna().any().any():
        raise ValueError("OHLCV contains missing or non-numeric values.")

    close = data["Close"]
    high = data["High"]
    low = data["Low"]
    volume = data["Volume"]

    previous_close = close.shift(1)

    true_range = pd.concat(
        [
            high - low,
            (high - previous_close).abs(),
            (low - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    rsi = _calculate_rsi(close, period=14)
    atr = _wilder_average(true_range, period=14)

    dollar_volume = close * volume
    prior_volume_average = volume.shift(1).rolling(20, min_periods=20).mean()

    latest = data.iloc[-1]
    last_date = pd.Timestamp(latest["Date"]).date().isoformat()

    def last_or_none(value: pd.Series | float) -> float | None:
        if isinstance(value, pd.Series):
            value = value.iloc[-1]

        return None if pd.isna(value) else float(value)

    relative_volume = prior_volume_average.iloc[-1]

    return {
        "Price USD": float(latest["Close"]),
        "Price As Of": last_date,
        "SMA 20 USD": last_or_none(close.rolling(20, min_periods=20).mean()),
        "SMA 50 USD": last_or_none(close.rolling(50, min_periods=50).mean()),
        "SMA 200 USD": last_or_none(close.rolling(200, min_periods=200).mean()),
        "EMA 8 USD": last_or_none(
            close.ewm(span=8, adjust=False, min_periods=8).mean()
        ),
        "EMA 21 USD": last_or_none(
            close.ewm(span=21, adjust=False, min_periods=21).mean()
        ),
        "RSI 14": last_or_none(rsi),
        "ATR 14 USD": last_or_none(atr),
        "Relative Volume": (
            None
            if pd.isna(relative_volume) or relative_volume == 0
            else float(volume.iloc[-1] / relative_volume)
        ),
        "Average Dollar Volume USD": last_or_none(
            dollar_volume.rolling(20, min_periods=20).mean()
        ),
        "52W High USD": (
            last_or_none(high.tail(252).max()) if len(data) >= 252 else None
        ),
        "52W Low USD": (
            last_or_none(low.tail(252).min()) if len(data) >= 252 else None
        ),
    }
