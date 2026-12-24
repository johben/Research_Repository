# Technical Intelligence Dashboard

The Matching Companies → Technical View page is a local-first analysis workspace. It reads the existing Finviz SQLite database and the repository technical ledger; opening the page does not call Finviz.

## Sections

- **Market Scanner**: ticker and trend-state filters, position relative to SMA 200, minimum relative volume, and descriptive trend classifications. Green rows indicate price above SMA 200; red rows indicate below; missing SMA data is not classified as bearish. Relative Volume is latest-session volume divided by the prior 20-session average volume.
- **Comparative Analysis**: select up to eight tickers and compare normalized closing-price performance. Every selected series is rebased to 100 on the first shared trading date, avoiding different start-date bias.
- **Unusual Activity**: recent 20-session events for SMA 200 crosses, EMA 8/21 crosses, relative volume at least 2x the prior 20-session average, and ATR percentage at least 1.5x its prior 20-session median.
- **Technical Chart**: OHLC candlesticks, SMA 50/200, EMA 8/21, volume, Wilder RSI 14, and Wilder ATR 14. Select a visible window of 3 months, 6 months, 1 year, 2 years, or all available history. Indicators are calculated on the full available history before the visible window is applied, preserving the required warm-up observations for SMA 200 and other indicators.

## Data semantics

- Historical OHLCV is read from the existing local `ohlcv_daily` SQLite table.
- The dashboard does not make new provider requests or modify the database.
- Comparisons use common trading dates only.
- Events are rule-based observations, not trading recommendations.
- Missing or insufficient data is explicitly left unclassified.
- No market data, API credentials, SQLite database, or generated reports are committed.
