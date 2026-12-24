from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from services.finviz_indicators import _calculate_rsi, _wilder_average


def normalized_performance(history: pd.DataFrame, tickers: list[str], sessions: int = 252) -> pd.DataFrame:
    """Rebase each selected close series to 100 at its first shared date."""
    if history.empty or not tickers:
        return pd.DataFrame()
    frame = history[history["Ticker"].isin(tickers)].copy()
    frame["Date"] = pd.to_datetime(frame["Date"], errors="coerce")
    frame["Close"] = pd.to_numeric(frame["Close"], errors="coerce")
    frame = frame.dropna(subset=["Date", "Close"]).sort_values(["Date", "Ticker"])
    dates = sorted(frame["Date"].unique())
    if sessions > 0 and len(dates) > sessions:
        frame = frame[frame["Date"].isin(dates[-sessions:])]
    pivot = frame.pivot_table(index="Date", columns="Ticker", values="Close", aggfunc="last").sort_index()
    pivot = pivot.dropna(axis=0, how="any")
    if pivot.empty:
        return pd.DataFrame()
    return pivot.divide(pivot.iloc[0]).multiply(100)


def performance_figure(performance: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    for ticker in performance.columns:
        fig.add_trace(go.Scatter(x=performance.index, y=performance[ticker], mode="lines", name=str(ticker)))
    fig.add_hline(y=100, line_dash="dot", line_color="gray")
    fig.update_layout(title="Relative performance (base 100)", xaxis_title="Date", yaxis_title="Indexed close", hovermode="x unified", legend_title="Ticker")
    return fig


def price_technical_figure(history: pd.DataFrame, ticker: str, sessions: int = 252) -> go.Figure:
    """Calculate indicators on full available history, then limit the visible chart window.

    Keeping the pre-window observations for indicator calculation prevents SMA 200
    (and other rolling indicators) from restarting at the left edge of the chart.
    Set sessions=0 to display all available observations.
    """
    data = history[history["Ticker"] == ticker].copy()
    if data.empty:
        return go.Figure()
    data["Date"] = pd.to_datetime(data["Date"], errors="coerce")
    data = data.dropna(subset=["Date"]).sort_values("Date").drop_duplicates("Date").reset_index(drop=True)
    for column in ["Open", "High", "Low", "Close", "Volume"]:
        data[column] = pd.to_numeric(data[column], errors="coerce")
    close = data["Close"]
    high, low = data["High"], data["Low"]
    data["SMA 50"] = close.rolling(50, min_periods=50).mean()
    data["SMA 200"] = close.rolling(200, min_periods=200).mean()
    data["EMA 8"] = close.ewm(span=8, adjust=False, min_periods=8).mean()
    data["EMA 21"] = close.ewm(span=21, adjust=False, min_periods=21).mean()
    data["RSI 14"] = _calculate_rsi(close, period=14)
    previous_close = close.shift(1)
    true_range = pd.concat([(high-low), (high-previous_close).abs(), (low-previous_close).abs()], axis=1).max(axis=1)
    data["ATR 14"] = _wilder_average(true_range, period=14)

    if sessions > 0 and len(data) > sessions:
        data = data.tail(sessions).copy()

    fig = make_subplots(rows=4, cols=1, shared_xaxes=True, vertical_spacing=0.035,
        row_heights=[0.52,0.17,0.16,0.15],
        subplot_titles=(f"{ticker} · Price and moving averages","Volume","RSI 14","ATR 14"))
    fig.add_trace(go.Candlestick(x=data["Date"], open=data["Open"], high=data["High"], low=data["Low"], close=data["Close"], name="OHLC"), row=1,col=1)
    for column in ["SMA 50","SMA 200","EMA 8","EMA 21"]:
        fig.add_trace(go.Scatter(x=data["Date"], y=data[column], mode="lines", name=column), row=1,col=1)
    fig.add_trace(go.Bar(x=data["Date"], y=data["Volume"], name="Volume"), row=2,col=1)
    fig.add_trace(go.Scatter(x=data["Date"], y=data["RSI 14"], mode="lines", name="RSI 14"), row=3,col=1)
    fig.add_hline(y=70, line_dash="dot", line_color="gray", row=3,col=1)
    fig.add_hline(y=30, line_dash="dot", line_color="gray", row=3,col=1)
    fig.add_trace(go.Scatter(x=data["Date"], y=data["ATR 14"], mode="lines", name="ATR 14"), row=4,col=1)
    fig.update_layout(height=1000, xaxis_rangeslider_visible=False, hovermode="x unified", legend_orientation="h")
    return fig
