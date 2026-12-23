from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.finviz_client import FinvizClient, FinvizConfig, FinvizError
from services.finviz_pipeline import FinvizPipeline
from services.finviz_store import FinvizLocalStore


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch Finviz Elite screener and/or daily OHLCV into local SQLite.")
    parser.add_argument("--screener", action="store_true", help="Fetch and store one screener snapshot.")
    parser.add_argument("--tickers", nargs="+", help="Explicit ticker symbols for historical OHLCV refresh.")
    parser.add_argument("--filters", help="Optional Finviz screener filter expression.")
    args = parser.parse_args()

    if not args.screener and not args.tickers:
        parser.error("Choose --screener, --tickers, or both.")

    try:
        client = FinvizClient(FinvizConfig.from_env())
        pipeline = FinvizPipeline(client, FinvizLocalStore())
        if args.screener:
            tickers = pipeline.refresh_screener(filters=args.filters)
            print(f"Screener rows stored locally: {len(tickers)}")
        if args.tickers:
            results = pipeline.refresh_universe(args.tickers)
            for result in results:
                if "error" in result:
                    print(f"{result['ticker']}: ERROR - {result['error']}")
                else:
                    print(f"{result['ticker']}: {result['history_rows']} OHLCV rows stored; metrics calculated")
            failures = sum("error" in result for result in results)
            print(f"Completed: {len(results) - failures} succeeded, {failures} failed.")
            return 1 if failures else 0
    except (FinvizError, ValueError, OSError) as exc:
        print(f"Finviz sync failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
