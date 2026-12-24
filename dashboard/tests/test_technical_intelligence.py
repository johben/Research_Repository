import pandas as pd
import pytest
from services.finviz_indicators import _wilder_average, calculate_technical_metrics
from services.technical_charts import normalized_performance, price_technical_figure
from services.technical_scanner import build_technical_scanner, filter_scanner
from services.technical_signals import detect_unusual_activity


def test_scanner_classifies_above_sma200_without_missing_as_bearish():
    frame = pd.DataFrame(
        [
            {
                "Ticker": "AAA",
                "Price USD": 120,
                "SMA 50 USD": 115,
                "SMA 200 USD": 100,
                "EMA 8 USD": 119,
                "EMA 21 USD": 110,
                "RSI 14": 60,
                "Relative Volume": 1.2,
            },
            {
                "Ticker": "BBB",
                "Price USD": 90,
                "SMA 200 USD": 100,
            },
            {
                "Ticker": "CCC",
                "Price USD": 10,
                "SMA 200 USD": None,
            },
        ]
    )
    result = build_technical_scanner(frame).set_index("Ticker")
    assert result.loc["AAA", "Trend State"] == "Bullish"
    assert bool(result.loc["AAA", "Above SMA 200"]) is True
    assert result.loc["BBB", "Trend State"] == "Bearish"
    assert result.loc["CCC", "Trend State"] == "Insufficient Data"


def test_scanner_filters_state_and_sma200():
    frame = build_technical_scanner(
        pd.DataFrame(
            [
                {"Ticker": "AAA", "Price USD": 120, "SMA 200 USD": 100},
                {"Ticker": "BBB", "Price USD": 80, "SMA 200 USD": 100},
            ]
        )
    )
    result = filter_scanner(frame, states=["Bearish"], above_sma200="Below")
    assert result["Ticker"].tolist() == ["BBB"]


def test_normalized_performance_uses_common_dates_and_base_100():
    history = pd.DataFrame(
        [
            {"Ticker": "AAA", "Date": "2026-01-01", "Close": 10},
            {"Ticker": "AAA", "Date": "2026-01-02", "Close": 11},
            {"Ticker": "BBB", "Date": "2026-01-01", "Close": 20},
            {"Ticker": "BBB", "Date": "2026-01-02", "Close": 18},
        ]
    )
    result = normalized_performance(history, ["AAA", "BBB"], 0)
    assert result.iloc[0].tolist() == [100, 100]
    assert result.iloc[-1]["AAA"] == pytest.approx(110)
    assert result.iloc[-1]["BBB"] == pytest.approx(90)


def test_unusual_activity_detects_volume_spike():
    rows = []
    dates = pd.date_range("2025-01-01", periods=230, freq="B")
    for i, day in enumerate(dates):
        volume = 1000
        if i == 229:
            volume = 3000
        rows.append(
            {
                "Ticker": "AAA",
                "Date": day,
                "Open": 100 + i * 0.1,
                "High": 102 + i * 0.1,
                "Low": 99 + i * 0.1,
                "Close": 101 + i * 0.1,
                "Volume": volume,
            }
        )
    events = detect_unusual_activity(pd.DataFrame(rows))
    assert "Unusual Volume" in events["Signal"].tolist()


def test_unusual_activity_uses_canonical_wilder_atr():
    rows = []
    dates = pd.date_range("2025-01-01", periods=230, freq="B")

    for i, day in enumerate(dates):
        close = 100 + i * 0.1
        price_range = 2 + (i % 7) * 0.7

        rows.append(
            {
                "Ticker": "AAA",
                "Date": day,
                "Open": close,
                "High": close + price_range / 2,
                "Low": close - price_range / 2,
                "Close": close,
                "Volume": 3000 if i == 229 else 1000,
            }
        )

    history = pd.DataFrame(rows)

    previous_close = history["Close"].shift(1)
    true_range = pd.concat(
        [
            history["High"] - history["Low"],
            (history["High"] - previous_close).abs(),
            (history["Low"] - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    expected_atr = _wilder_average(true_range, period=14).iloc[-1]
    expected_atr_pct = expected_atr / history["Close"].iloc[-1] * 100

    events = detect_unusual_activity(history)
    volume_event = events.loc[events["Signal"] == "Unusual Volume"]

    assert not volume_event.empty
    assert volume_event.iloc[0]["ATR %"] == pytest.approx(expected_atr_pct)


def test_local_store_loads_universe_history(tmp_path):
    from services.finviz_store import FinvizLocalStore

    store = FinvizLocalStore(tmp_path / "market.sqlite3")
    frame = pd.DataFrame(
        [
            {
                "Date": pd.Timestamp("2026-12-23"),
                "Open": 10.0,
                "High": 12.0,
                "Low": 9.0,
                "Close": 11.0,
                "Volume": 1000.0,
            }
        ]
    )
    store.save_ohlcv("AAA", frame, "local-test")
    store.save_ohlcv("BBB", frame.assign(Close=21.0), "local-test")
    loaded = store.load_ohlcv_universe(["AAA"])
    assert loaded["Ticker"].unique().tolist() == ["AAA"]
    assert loaded.iloc[0]["Close"] == 11.0


def test_chart_calculates_sma200_before_applying_visible_window():
    rows = []
    dates = pd.date_range("2025-01-01", periods=451, freq="B")
    for i, day in enumerate(dates):
        close = 100 + i * 0.1
        rows.append(
            {
                "Ticker": "AAA",
                "Date": day,
                "Open": close,
                "High": close + 1,
                "Low": close - 1,
                "Close": close,
                "Volume": 1000,
            }
        )
    figure = price_technical_figure(pd.DataFrame(rows), "AAA", sessions=252)
    sma200 = next(trace for trace in figure.data if trace.name == "SMA 200")
    assert len(sma200.y) == 252
    assert pd.notna(sma200.y[0])
    assert len(figure.data[0].x) == 252


def test_relative_volume_is_latest_volume_over_prior_20_session_average():
    rows = []
    dates = pd.date_range("2025-01-01", periods=21, freq="B")
    for i, day in enumerate(dates):
        volume = 3000 if i == 20 else 1000
        rows.append(
            {
                "Date": day,
                "Open": 10,
                "High": 11,
                "Low": 9,
                "Close": 10,
                "Volume": volume,
            }
        )
    metrics = calculate_technical_metrics(pd.DataFrame(rows))
    assert metrics["Relative Volume"] == pytest.approx(3.0)
