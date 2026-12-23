from __future__ import annotations
import pandas as pd
from models.repository import RepositorySnapshot

def available_tickers(snapshot: RepositorySnapshot) -> list[str]:
    universe = snapshot.table("universe.csv")
    tickers = set(snapshot.profiles) | set(snapshot.theses) | set(snapshot.company_documents)
    if "Ticker" in universe.columns:
        tickers.update(universe["Ticker"].dropna().astype(str).str.strip())
    for path in ("financial_metrics.csv", "quarterly_review.csv", "catalysts.csv"):
        frame = snapshot.table(path)
        if "Ticker" in frame.columns:
            tickers.update(frame["Ticker"].dropna().astype(str).str.strip())
    return sorted(ticker for ticker in tickers if ticker)

def company_rows(snapshot: RepositorySnapshot, path: str, ticker: str) -> pd.DataFrame:
    frame = snapshot.table(path)
    if "Ticker" not in frame.columns:
        return pd.DataFrame()
    return frame[frame["Ticker"].astype(str).str.strip().str.upper() == ticker.upper()].copy()

def company_document(snapshot: RepositorySnapshot, ticker: str, filename: str, default=None):
    documents = snapshot.company_documents.get(ticker.upper(), {})
    return documents.get(filename, default)

def score_coverage(scores: pd.DataFrame, ticker: str, canonical_weights: dict[str, int]) -> dict[str, object]:
    if scores.empty or "Ticker" not in scores.columns:
        return {"completed_categories": 0, "coverage_points": 0, "final_score": None}
    rows = scores[scores["Ticker"].astype(str).str.upper() == ticker.upper()]
    completed_categories = set()
    weighted_total = 0.0
    coverage = 0
    for _, row in rows.iterrows():
        category = str(row.get("Category", "")).strip()
        if category not in canonical_weights or category in completed_categories:
            continue
        try:
            weight = float(row.get("Weight (points)", ""))
            rating = float(row.get("Rating (0-5)", ""))
        except (TypeError, ValueError):
            continue
        evidence = str(row.get("Evidence", "")).strip()
        if weight != canonical_weights[category] or not 0 <= rating <= 5 or not evidence:
            continue
        completed_categories.add(category)
        coverage += canonical_weights[category]
        weighted_total += rating * canonical_weights[category] / 5
    complete = completed_categories == set(canonical_weights) and coverage == sum(canonical_weights.values()) == 100
    return {
        "completed_categories": len(completed_categories),
        "coverage_points": coverage,
        "final_score": weighted_total if complete else None,
    }
