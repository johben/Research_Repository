from __future__ import annotations

from datetime import date
import pandas as pd

TECHNICAL_COLUMNS = [
    "Ticker", "Price USD", "Price As Of", "SMA 20 USD", "SMA 50 USD",
    "SMA 200 USD", "EMA 8 USD", "EMA 21 USD", "RSI 14", "ATR 14 USD",
    "Relative Volume", "Average Dollar Volume USD", "52W High USD",
    "52W Low USD", "Technical Source URL", "Technical Source Type",
    "Verified At", "Notes",
]
NUMERIC_COLUMNS = [
    "Price USD", "SMA 20 USD", "SMA 50 USD", "SMA 200 USD", "EMA 8 USD",
    "EMA 21 USD", "RSI 14", "ATR 14 USD", "Relative Volume",
    "Average Dollar Volume USD", "52W High USD", "52W Low USD",
]
REQUIRED_COLUMNS = ["Ticker", "Price As Of", "Technical Source URL", "Technical Source Type"]


def prepare_technical_data(frame: pd.DataFrame, tickers: list[str] | None = None) -> pd.DataFrame:
    """Normalize the ledger to its canonical schema without calculating missing metrics."""
    if frame.empty:
        return pd.DataFrame(columns=TECHNICAL_COLUMNS)

    result = frame.copy()
    result.columns = [str(column).replace("\\ufeff", "").strip() for column in result.columns]
    # Always expose the complete canonical schema. Missing fields are NA, never zero.
    if "Ticker" not in result.columns:
        return pd.DataFrame(columns=TECHNICAL_COLUMNS)
    for column in TECHNICAL_COLUMNS:
        if column not in result.columns:
            result[column] = pd.NA
    result = result.reindex(columns=TECHNICAL_COLUMNS)

    result["Ticker"] = result["Ticker"].fillna("").astype(str).str.strip().str.upper()
    if tickers is not None:
        wanted = {str(t).strip().upper() for t in tickers}
        result = result[result["Ticker"].isin(wanted)].copy()

    for column in NUMERIC_COLUMNS:
        values = (
            result[column].astype("string").str.replace(",", "", regex=False)
            .str.replace("$", "", regex=False)
        )
        result[column] = pd.to_numeric(values, errors="coerce")
    for column in ["Price As Of", "Verified At"]:
        result[column] = pd.to_datetime(result[column], errors="coerce").dt.date
    return result.reset_index(drop=True)


def validate_technical_data(frame: pd.DataFrame, as_of: date | None = None, stale_after_days: int = 7) -> list[str]:
    """Return actionable data-quality issues. Missing metrics remain missing, never zero."""
    if frame.empty:
        return []
    issues: list[str] = []
    normalized_columns = [str(column).replace("\\ufeff", "").strip() for column in frame.columns]
    missing = [column for column in REQUIRED_COLUMNS if column not in normalized_columns]
    if missing:
        return [f"technical_metrics.csv: missing required columns: {', '.join(missing)}"]

    data = prepare_technical_data(frame)
    if data["Ticker"].eq("").any():
        issues.append("Technical ledger contains blank ticker values.")
    if data.duplicated(["Ticker", "Price As Of"], keep=False).any():
        issues.append("Technical ledger contains duplicate ticker and Price As Of observations.")

    today = as_of or date.today()
    dates = pd.to_datetime(data["Price As Of"], errors="coerce")
    if dates.isna().any():
        issues.append("Technical ledger contains missing or invalid Price As Of dates.")
    elif ((pd.Timestamp(today) - dates).dt.days > stale_after_days).any():
        issues.append(f"Technical ledger contains observations older than {stale_after_days} calendar days.")
    if data["Technical Source URL"].astype("string").fillna("").str.strip().eq("").any():
        issues.append("Technical ledger contains observations without a source URL.")
    if data["Technical Source Type"].astype("string").fillna("").str.strip().eq("").any():
        issues.append("Technical ledger contains observations without a source type.")
    if data["RSI 14"].dropna().pipe(lambda values: (~values.between(0, 100)).any()):
        issues.append("RSI 14 contains values outside the valid 0–100 range.")
    for column in ["Price USD", "ATR 14 USD", "Average Dollar Volume USD", "Relative Volume"]:
        if data[column].dropna().lt(0).any():
            issues.append(f"{column} contains negative values.")
    both = data[["52W High USD", "52W Low USD"]].dropna()
    if (both["52W High USD"] < both["52W Low USD"]).any():
        issues.append("52W High USD is below 52W Low USD.")
    return issues


def combine_technical_sources(repository_frame: pd.DataFrame, local_frame: pd.DataFrame) -> pd.DataFrame:
    """Combine repository and local observations; local wins on duplicate ticker/date."""
    if repository_frame.empty:
        return prepare_technical_data(local_frame)
    if local_frame.empty:
        return prepare_technical_data(repository_frame)

    repository = repository_frame.copy()
    local = local_frame.copy()
    repository["_Source Priority"] = 0
    local["_Source Priority"] = 1
    combined = pd.concat([repository, local], ignore_index=True, sort=False)
    normalized = prepare_technical_data(combined)
    normalized["_Source Priority"] = combined["_Source Priority"].to_numpy()
    normalized = normalized.sort_values(
        ["Ticker", "Price As Of", "_Source Priority"], na_position="first"
    )
    normalized = normalized.drop_duplicates(
        ["Ticker", "Price As Of"], keep="last"
    ).drop(columns=["_Source Priority"])
    return normalized.reset_index(drop=True)


def technical_coverage(frame: pd.DataFrame, tickers: list[str]) -> dict[str, int]:
    normalized = prepare_technical_data(frame, tickers)
    recorded = int(normalized["Ticker"].nunique()) if not normalized.empty else 0
    company_count = len({str(t).strip().upper() for t in tickers})
    return {
        "companies": company_count,
        "with_observations": recorded,
        "without_observations": max(0, company_count - recorded),
    }
