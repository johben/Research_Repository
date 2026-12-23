import pandas as pd

from models.repository import RepositorySnapshot
from services.company_service import available_tickers, score_coverage
from config.scoring_weights import SCORING_WEIGHTS


def _snapshot():
    return RepositorySnapshot(
        tables={"universe.csv": pd.DataFrame({"Ticker": ["AEHR", "RSKD"]})},
        profiles={"RSKD": {"ticker": "RSKD"}},
        theses={},
        commit_sha="abc",
        loaded_at=pd.Timestamp("2026-01-01").to_pydatetime(),
    )


def test_available_tickers_includes_entire_universe():
    assert available_tickers(_snapshot()) == ["AEHR", "RSKD"]


def test_score_coverage_withholds_incomplete_score():
    rows = pd.DataFrame([{
        "Ticker": "RSKD", "Category": "TAM & Structural Growth",
        "Weight (points)": "15", "Rating (0-5)": "4", "Evidence": "SEC filing URL",
    }])
    result = score_coverage(rows, "RSKD", SCORING_WEIGHTS)
    assert result["completed_categories"] == 1
    assert result["coverage_points"] == 15
    assert result["final_score"] is None


def test_score_coverage_accepts_complete_100_point_evidence():
    rows = pd.DataFrame([
        {"Ticker": "RSKD", "Category": category, "Weight (points)": str(weight),
         "Rating (0-5)": "4", "Evidence": f"source-{index}"}
        for index, (category, weight) in enumerate(SCORING_WEIGHTS.items())
    ])
    result = score_coverage(rows, "RSKD", SCORING_WEIGHTS)
    assert result["coverage_points"] == 100
    assert result["completed_categories"] == 9
    assert result["final_score"] == 80.0


def test_duplicate_categories_cannot_complete_score():
    rows = pd.DataFrame([
        {"Ticker": "RSKD", "Category": "TAM & Structural Growth",
         "Weight (points)": "15", "Rating (0-5)": "4", "Evidence": "source-a"},
        {"Ticker": "RSKD", "Category": "TAM & Structural Growth",
         "Weight (points)": "15", "Rating (0-5)": "5", "Evidence": "source-b"},
    ])
    result = score_coverage(rows, "RSKD", SCORING_WEIGHTS)
    assert result["completed_categories"] == 1
    assert result["final_score"] is None
