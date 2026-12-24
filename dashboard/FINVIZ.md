# Finviz Elite local market-data integration

This integration is an opt-in backend service. It does not change the Streamlit routes,
the canonical GitHub CSV ledgers, or existing research workflows.

## Confirmed account endpoints

- Screener CSV: `https://elite.finviz.com/export/screener`
- Historical daily OHLCV CSV: `https://elite.finviz.com/export/stock`

The account's API token is supplied only through `FINVIZ_API_TOKEN`. It is passed
as an HTTPS request parameter and is never written to the database, repository, or
application logs. Do not paste the token into source files or commit local environment
files.

## Local setup (Fish shell)

From the `dashboard/` directory with the existing virtual environment active:

```fish
set -x FINVIZ_API_TOKEN "your-token"
set -x FINVIZ_SCREENER_FILTERS "fa_div_pos,sec_technology"
set -x FINVIZ_HISTORY_PERIOD "d"
```

The service uses the existing `requests` and `pandas` dependencies.

## Local storage

SQLite is stored outside the Git working tree by default:

`~/.local/share/next10bagger/finviz_market_data.sqlite3`

Override the location with the `FINVIZ_DB_PATH` environment variable. The database contains screener snapshots,
daily OHLCV, and derived technical metrics. It is not automatically synchronized
to GitHub or written into `technical_metrics.csv`.

## Data and indicator semantics

- Historical records are parsed as `MM/DD/YYYY` and sorted ascending.
- OHLCV rows are checked for positive prices, non-negative volume, and consistent
  high/low bounds. Duplicate dates are de-duplicated, keeping the last returned row.
- SMA 20/50/200 and EMA 8/21 use closing prices.
- RSI 14 uses Wilder-style exponential smoothing.
- ATR 14 uses Wilder-style smoothing of true range.
- Relative Volume is latest volume divided by the mean of the prior 20 sessions.
- Average Dollar Volume is the 20-session mean of close multiplied by volume.
- 52-week high/low use the latest 252 trading sessions and remain missing if fewer
  than 252 observations are available.
- Values are calculated from the raw Finviz OHLCV response. Split/dividend adjustment
  semantics have not yet been independently confirmed; do not assume adjusted prices.

## Rate limits and execution

A shared rolling-window limiter allows at most 10 requests per 5 seconds across
all client calls. HTTP 429 responses honor `Retry-After`; transient 5xx responses
use bounded exponential backoff. Universe refresh is sequential and records
per-ticker failures without aborting the remaining symbols.

Use the CLI from `dashboard/` after activating the virtual environment:

```fish
python scripts/finviz_sync.py --screener
python scripts/finviz_sync.py --tickers MSFT NVDA
```

The first command stores a screener snapshot and prints the matched ticker count.
The second fetches daily history for only the explicitly supplied tickers, stores it
locally, and calculates metrics. Screener results never trigger a bulk history job
implicitly. Start with a small pilot before running the full universe.

For programmatic use, instantiate `FinvizClient(FinvizConfig.from_env())`, then
`FinvizPipeline(client, FinvizLocalStore())`. Use `refresh_screener()` and
`refresh_universe(tickers)` to execute the same operations.

## Tests

Run from `dashboard/`:

```fish
pytest -q tests/test_finviz_integration.py
```
