# 100-ticker Finviz ingestion

This workflow extends the Finviz Elite integration with resumable, sequential
historical ingestion for the canonical 100-symbol universe in the repository-root
`universe.csv`.

## Safety and execution model

- The full-universe operation is explicit: `--all` is required.
- The universe loader requires exactly 100 unique, syntactically valid ticker symbols.
- Requests run sequentially through the existing shared Finviz rate limiter. Run only one ingestion process at a time because the limiter is process-local.
- Per-symbol checkpoints are stored in the existing local SQLite database in
  `ingestion_checkpoints`; no checkpoint or OHLCV data is committed to Git.
- Successful symbols are skipped on subsequent runs. Failed symbols are skipped
  unless `--retry-failed` is supplied.
- Symbols explicitly rejected by Finviz with HTTP 400 and the exact response
  `Ticker not found.` are checkpointed as `unavailable`. They are skipped unless
  `--retry-unavailable` is supplied. Other HTTP 400 responses remain technical failures.
- `--force` refreshes successful symbols and retries failed or unavailable symbols.
- A process interrupted while a symbol is marked `running` can safely retry that
  symbol on the next invocation.
- OHLCV and derived metrics continue to use the existing Finviz pipeline and local
  store. Existing repository research ledgers are not modified.
- Error details are intentionally suppressed in persistent checkpoints to avoid
  accidentally storing request URLs or credentials.

## Pilot before full ingestion

Run from `dashboard/` with the virtual environment active and
`FINVIZ_API_TOKEN` configured:

```fish
# First 5 symbols from the canonical universe
python scripts/finviz_ingest_universe.py --all --limit 5 --report /tmp/finviz-pilot-5.csv

# Continue with the next 15; successful symbols from the pilot are skipped
python scripts/finviz_ingest_universe.py --all --limit 20 --report /tmp/finviz-pilot-20.csv

# Complete the remaining universe
python scripts/finviz_ingest_universe.py --all --report /tmp/finviz-universe-100.csv
```

The report path is optional. The examples write to `/tmp` so generated reports stay outside the Git working tree.
Do not commit generated reports or market-data files.

## Recovery and refresh

```fish
# Retry only symbols that have a failed checkpoint
python scripts/finviz_ingest_universe.py --all --retry-failed

# Recheck symbols previously not recognized by Finviz
python scripts/finviz_ingest_universe.py --all --retry-unavailable

# Explicitly refresh all 100 symbols, including prior successes
python scripts/finviz_ingest_universe.py --all --force

# Ingest a small explicitly named diagnostic set
python scripts/finviz_ingest_universe.py --tickers MSFT NVDA
```

The command prints per-symbol outcomes and cumulative totals for success,
unavailable, failed, and running checkpoints. Unavailable symbols are reported
separately and do not make the command fail; technical failures still return a
non-zero exit code.

## Dashboard visibility

The Matching Companies → Technical View combines the repository's
`technical_metrics.csv` ledger with locally persisted Finviz observations from
the SQLite database. Local Finviz rows take precedence only when ticker and
observation date match. The dashboard reads the same `FINVIZ_DB_PATH` override
as the ingestion CLI, or the default user-local database path. No market data or
local database is committed to Git.

## Validation

Run the focused tests from `dashboard/`:

```fish
pytest -q tests/test_finviz_bulk_ingestion.py tests/test_finviz_integration.py tests/test_technical_data.py
```

The full 100-symbol run is deliberately not part of automated tests and must be
started manually after the pilot, data-quality review, and confirmation that the
local SQLite database has sufficient disk space.
