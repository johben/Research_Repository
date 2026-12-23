from __future__ import annotations

from collections.abc import Mapping
import pandas as pd

COVERAGE_DOMAINS = (
    "Issuer profile", "Market data", "Financials", "Investment thesis",
    "Research score", "Catalysts", "Quarterly review", "Source register",
)
DISPLAY_METRICS = (
    "Market Cap USD", "Revenue Growth YoY %", "Gross Margin %",
    "Free Cash Flow USD M", "Cash & Investments USD M", "Debt USD M",
    "Diluted Shares M", "Final score /100",
)

def _records(frame: pd.DataFrame, ticker: str) -> pd.DataFrame:
    if frame.empty or "Ticker" not in frame.columns:
        return pd.DataFrame()
    return frame[frame["Ticker"].astype(str).str.strip().str.upper() == ticker.upper()].copy()

def _has_value(row: Mapping, *columns: str) -> bool:
    return any(str(row.get(column, "") or "").strip() not in ("", "nan", "None", "N/A") for column in columns)

def _latest_record(frame: pd.DataFrame, date_columns: tuple[str, ...] = ()) -> dict:
    if frame.empty:
        return {}
    result = frame.copy()
    for column in date_columns:
        if column in result.columns:
            result["_sort_date"] = pd.to_datetime(result[column], errors="coerce")
            result = result.sort_values("_sort_date", na_position="first")
            break
    return result.iloc[-1].to_dict()

def _domain_presence(snapshot, ticker: str) -> dict[str, bool]:
    issuer = _records(snapshot.table("issuer_profiles.csv"), ticker)
    market = _records(snapshot.table("market_data.csv"), ticker)
    financials = _records(snapshot.table("financial_metrics.csv"), ticker)
    scores = _records(snapshot.table("research_scores.csv"), ticker)
    catalysts = _records(snapshot.table("catalysts.csv"), ticker)
    quarterly = _records(snapshot.table("quarterly_review.csv"), ticker)
    sources = _records(snapshot.table("sources/source-register.csv"), ticker)
    thesis = bool(str(snapshot.theses.get(ticker, "")).strip())
    issuer_row = _latest_record(issuer)
    market_row = _latest_record(market, ("Market Cap As Of",))
    return {
        "Issuer profile": _has_value(issuer_row, "Legal Name", "Listing Status", "Country of Incorporation", "Source URL"),
        "Market data": _has_value(market_row, "Market Cap USD", "Price USD", "ADV USD") and _has_value(market_row, "Market Data Source URL"),
        "Financials": not financials.empty and _has_value(_latest_record(financials, ("Data As Of",)), "Revenue USD M", "Revenue Growth YoY %", "Gross Margin %"),
        "Investment thesis": thesis,
        "Research score": not scores.empty,
        "Catalysts": not catalysts.empty,
        "Quarterly review": not quarterly.empty,
        "Source register": not sources.empty,
    }

def build_research_intelligence(snapshot) -> tuple[pd.DataFrame, pd.DataFrame]:
    universe = snapshot.table("universe.csv")
    priority = snapshot.table("priority_research.csv")
    score_frame = snapshot.table("research_scores.csv")
    financials = snapshot.table("financial_metrics.csv")
    market = snapshot.table("market_data.csv")
    rows = []
    if universe.empty or "Ticker" not in universe.columns:
        return pd.DataFrame(), pd.DataFrame()
    priority_by_ticker = {}
    if not priority.empty and "Ticker" in priority.columns:
        priority_by_ticker = {str(r.get("Ticker", "")).upper(): r for r in priority.to_dict("records")}
    for base in universe.to_dict("records"):
        ticker = str(base.get("Ticker", "")).strip().upper()
        if not ticker:
            continue
        p = priority_by_ticker.get(ticker, {})
        domains = _domain_presence(snapshot, ticker)
        coverage_count = sum(domains.values())
        score_rows = _records(score_frame, ticker)
        score_complete = False
        score_value = None
        if not score_rows.empty:
            from services.scoring_service import score_ticker
            score_result = score_ticker(score_frame, ticker)
            score_complete = bool(score_result.get("complete"))
            score_value = score_result.get("final_score")
        financial_row = _latest_record(_records(financials, ticker), ("Data As Of",))
        market_row = _latest_record(_records(market, ticker), ("Market Cap As Of",))
        market_cap = market_row.get("Market Cap USD") or base.get("Market Cap USD", "")
        missing = [name for name, present in domains.items() if not present]
        if not domains["Issuer profile"] or not domains["Market data"]:
            next_action = "Complete issuer and market-data evidence"
        elif not domains["Financials"]:
            next_action = "Add latest filing-backed financial metrics"
        elif not domains["Investment thesis"]:
            next_action = "Document bull/bear thesis and key diligence questions"
        elif not domains["Catalysts"]:
            next_action = "Record dated or explicitly undated catalysts with sources"
        elif not domains["Quarterly review"]:
            next_action = "Complete the latest quarterly review"
        elif not score_complete:
            next_action = "Complete evidence-backed 100-point research score"
        elif not domains["Source register"]:
            next_action = "Register primary sources and verification dates"
        else:
            next_action = "Review thesis, valuation and next decision"
        rows.append({
            "Ticker": ticker,
            "Company": base.get("Company", ""),
            "Sector": base.get("Sector", ""),
            "Industry": base.get("Industry", ""),
            "Research Status": p.get("Research Status", base.get("Research Status", "")),
            "Priority": p.get("Priority", base.get("Priority", "")),
            "Research Coverage": f"{coverage_count}/{len(COVERAGE_DOMAINS)}",
            "Coverage Domains Complete": coverage_count,
            "Missing Evidence": ", ".join(missing),
            "Score Complete": "Yes" if score_complete else "No",
            "Final Score /100": score_value if score_complete else None,
            "Market Cap USD": market_cap,
            "Revenue Growth YoY %": financial_row.get("Revenue Growth YoY %", ""),
            "Gross Margin %": financial_row.get("Gross Margin %", ""),
            "Next Action": next_action,
        })
    result = pd.DataFrame(rows)
    # This is a workflow queue, not an investment ranking or inferred expected return.
    priority_order = {"High": 0, "Medium": 1, "Low": 2}
    result["_priority_order"] = result["Priority"].map(priority_order).fillna(3)
    result = result.sort_values(["_priority_order", "Coverage Domains Complete", "Ticker"], ascending=[True, True, True]).drop(columns="_priority_order")
    comparison = result.copy()
    return result.reset_index(drop=True), comparison.reset_index(drop=True)

def build_comparison(snapshot, tickers: list[str]) -> pd.DataFrame:
    universe = snapshot.table("universe.csv")
    queue, _ = build_research_intelligence(snapshot)
    selected = queue[queue["Ticker"].isin([t.upper() for t in tickers])].copy()
    if selected.empty:
        return pd.DataFrame(columns=["Metric", *tickers])
    rows = []
    for _, company in selected.iterrows():
        ticker = company["Ticker"]
        metric_values = {
            "Market Cap USD": company.get("Market Cap USD", ""),
            "Revenue Growth YoY %": company.get("Revenue Growth YoY %", ""),
            "Gross Margin %": company.get("Gross Margin %", ""),
            "Research coverage": company.get("Research Coverage", ""),
            "Final score /100": company.get("Final Score /100"),
            "Research status": company.get("Research Status", ""),
            "Next action": company.get("Next Action", ""),
        }
        for metric, value in metric_values.items():
            rows.append({"Metric": metric, "Ticker": ticker, "Value": value if value not in (None, "") else "N/A"})
    long = pd.DataFrame(rows)
    return long.pivot(index="Metric", columns="Ticker", values="Value").reset_index()
