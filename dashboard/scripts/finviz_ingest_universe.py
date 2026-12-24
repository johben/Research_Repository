from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.finviz_bulk_ingestion import FinvizBulkIngestion, load_universe_tickers
from services.finviz_client import FinvizClient, FinvizConfig, FinvizError
from services.finviz_pipeline import FinvizPipeline
from services.finviz_store import FinvizLocalStore


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Checkpointed, sequential Finviz Elite ingestion for the research universe."
    )
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--all", action="store_true", help="Ingest the canonical 100-ticker universe.")
    selection.add_argument("--tickers", nargs="+", help="Ingest only explicitly supplied ticker symbols.")
    parser.add_argument("--limit", type=int, help="Process only the first N symbols (useful for pilot runs).")
    parser.add_argument("--retry-failed", action="store_true", help="Retry symbols with a previous failed checkpoint.")
    parser.add_argument("--retry-unavailable", action="store_true", help="Retry symbols previously not recognized by Finviz.")
    parser.add_argument("--force", action="store_true", help="Refresh even symbols already marked successful.")
    parser.add_argument("--report", type=Path, help="Optional CSV path for this run's outcome report.")
    args = parser.parse_args()

    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive.")
    if args.tickers and args.limit is not None:
        parser.error("Use either explicit --tickers or --limit, not both.")

    try:
        tickers = (
            load_universe_tickers(repo_root / "universe.csv", expected_count=100)
            if args.all or args.limit is not None
            else [ticker.strip().upper() for ticker in args.tickers]
        )
        store = FinvizLocalStore()
        pipeline = FinvizPipeline(FinvizClient(FinvizConfig.from_env()), store)
        ingestion = FinvizBulkIngestion(pipeline, store.db_path)

        def report_result(result: dict[str, object]) -> None:
            status = str(result["status"]).upper()
            detail = result.get("history_rows", result.get("error_type", result.get("reason", "")))
            print(f"{result['ticker']}: {status} {detail}")

        results = ingestion.run(
            tickers,
            retry_failed=args.retry_failed,
            retry_unavailable=args.retry_unavailable,
            force=args.force,
            limit=args.limit,
            on_result=report_result,
        )
        summary = ingestion.summary()
        run_failures = sum(result["status"] == "failed" for result in results)
        run_unavailable = sum(result["status"] == "unavailable" for result in results)
        print(
            "Run summary: "
            f"{sum(result['status'] == 'success' for result in results)} succeeded, "
            f"{sum(result['status'] == 'skipped' for result in results)} skipped, "
            f"{run_unavailable} unavailable, {run_failures} failed."
        )
        print(
            "Checkpoint totals: "
            f"{summary['success']} successful, {summary['unavailable']} unavailable, "
            f"{summary['failed']} failed, {summary['running']} running."
        )

        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            fields = ["ticker", "status", "history_rows", "error_type", "reason"]
            with args.report.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
                writer.writeheader()
                writer.writerows(results)
            print(f"Run report written to: {args.report}")

        return 1 if run_failures else 0
    except (FinvizError, ValueError, OSError) as exc:
        print(f"Finviz ingestion failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
