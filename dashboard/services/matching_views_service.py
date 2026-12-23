from __future__ import annotations

import pandas as pd


FINANCIAL_NUMERIC_COLUMNS = [
    "Revenue USD M", "Revenue Growth YoY %", "Gross Profit USD M",
    "Gross Margin %", "Operating Income USD M", "Net Income USD M",
    "Adjusted EBITDA USD M", "Free Cash Flow USD M",
    "Cash & Investments USD M", "Debt USD M", "SBC USD M", "Diluted Shares M",
]


def prepare_financial_history(
    financial_metrics: pd.DataFrame,
    tickers: list[str] | None = None,
) -> pd.DataFrame:
    """Return filing-backed financial rows for selected tickers without imputing missing values."""
    if financial_metrics.empty or "Ticker" not in financial_metrics.columns:
        return pd.DataFrame()
    result = financial_metrics.copy()
    result.columns = [str(column).replace("\ufeff", "").strip() for column in result.columns]
    result["Ticker"] = result["Ticker"].astype(str).str.strip().str.upper()
    if tickers is not None:
        normalized = {str(ticker).strip().upper() for ticker in tickers}
        result = result[result["Ticker"].isin(normalized)].copy()
    if result.empty:
        return result
    for column in FINANCIAL_NUMERIC_COLUMNS:
        if column in result.columns:
            values = result[column].astype(str).str.replace(",", "", regex=False).str.replace("$", "", regex=False).str.replace("%", "", regex=False)
            result[column] = pd.to_numeric(values.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA}), errors="coerce")
    return result
