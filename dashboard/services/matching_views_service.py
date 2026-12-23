from __future__ import annotations

import re

import pandas as pd


FINANCIAL_NUMERIC_COLUMNS = [
    "Revenue USD M", "Revenue Growth YoY %", "Gross Profit USD M",
    "Gross Margin %", "Operating Income USD M", "Net Income USD M",
    "Adjusted EBITDA USD M", "Free Cash Flow USD M",
    "Cash & Investments USD M", "Debt USD M", "SBC USD M", "Diluted Shares M",
]


def classify_fiscal_period(value: object) -> tuple[str, int, int]:
    """Classify a fiscal-period label without treating YTD values as quarterly values."""
    if pd.isna(value):
        return "Other", 0, 0
    label = str(value).strip().upper()
    quarter = re.search(r"\bQ([1-4])\s*[-/]?\s*(20\d{2})\b", label)
    if quarter:
        return "Quarterly", int(quarter.group(2)), int(quarter.group(1))
    ytd = re.search(r"\b(3M|6M|9M|YTD)\s*[-/]?\s*(20\d{2})\b", label)
    if ytd:
        month_order = {"3M": 3, "6M": 6, "9M": 9, "YTD": 12}
        token = ytd.group(1)
        return "YTD", int(ytd.group(2)), month_order[token]
    annual = re.search(r"\b(FY|FULL YEAR|ANNUAL)\s*[-/]?\s*(20\d{2})\b", label)
    if annual:
        return "Annual", int(annual.group(2)), 12
    year = re.search(r"\b(20\d{2})\b", label)
    if year:
        return "Other", int(year.group(1)), 0
    return "Other", 0, 0


def prepare_financial_history(
    financial_metrics: pd.DataFrame,
    tickers: list[str] | None = None,
) -> pd.DataFrame:
    """Return filing-backed financial rows with comparable fiscal-period metadata."""
    if financial_metrics.empty:
        return pd.DataFrame()
    result = financial_metrics.copy()
    result.columns = [str(column).replace("\ufeff", "").strip() for column in result.columns]
    if "Ticker" not in result.columns:
        return pd.DataFrame()
    result["Ticker"] = result["Ticker"].astype(str).str.strip().str.upper()
    if tickers is not None:
        normalized = {str(ticker).strip().upper() for ticker in tickers}
        result = result[result["Ticker"].isin(normalized)].copy()
    if result.empty:
        return result
    for column in FINANCIAL_NUMERIC_COLUMNS:
        if column in result.columns:
            values = (
                result[column].astype(str)
                .str.replace(",", "", regex=False)
                .str.replace("$", "", regex=False)
                .str.replace("%", "", regex=False)
            )
            result[column] = pd.to_numeric(
                values.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA}),
                errors="coerce",
            )
    if "Fiscal Period" in result.columns:
        period_meta = result["Fiscal Period"].map(classify_fiscal_period)
        result["Period Type"] = period_meta.map(lambda item: item[0])
        result["_Fiscal Year"] = period_meta.map(lambda item: item[1])
        result["_Period Order"] = period_meta.map(lambda item: item[2])
        result = result.sort_values(
            ["_Fiscal Year", "_Period Order", "Ticker"],
            kind="stable",
        ).reset_index(drop=True)
    return result


def fundamental_chart_mode(chart_data: pd.DataFrame) -> str:
    """Choose a truthful visual for the amount and shape of comparable observations."""
    if chart_data.empty or not chart_data.notna().any().any():
        return "empty"
    if int(chart_data.notna().sum().sum()) == 1:
        return "single_observation"
    if len(chart_data.index) == 1:
        return "company_comparison"
    return "trend"
