import pandas as pd

from services.matching_service import build_matching_universe, filter_matching_universe


def test_build_matching_universe_preserves_discovery_rows_and_enriches_priority():
    universe = pd.DataFrame([
        {"Ticker": "AEHR", "Company": "Aehr Test Systems", "Sector": "Semiconductors", "Market Cap USD": ""},
        {"Ticker": "RSKD", "Company": "Riskified", "Sector": "Fintech", "Market Cap USD": "1420000000"},
    ])
    priority = pd.DataFrame([{"Ticker": "RSKD", "Priority": "High", "Preliminary Rank": "1"}])
    result = build_matching_universe(universe, priority, pd.DataFrame())
    assert set(result["Ticker"]) == {"AEHR", "RSKD"}
    assert result.loc[result["Ticker"] == "RSKD", "Priority"].iloc[0] == "High"
    assert result.loc[result["Ticker"] == "RSKD", "Preliminary Rank"].iloc[0] == "1"
    assert pd.isna(result.loc[result["Ticker"] == "AEHR", "Market Cap USD"].iloc[0])


def test_filter_supports_search_and_multiple_dimensions():
    frame = pd.DataFrame([
        {"Ticker": "AEHR", "Company": "Aehr Test", "Sector": "Semiconductors", "Exchange": "NASDAQ", "Research Status": "Initial screen", "Priority": "Medium", "Market Cap USD": pd.NA, "Score Complete": False},
        {"Ticker": "RSKD", "Company": "Riskified", "Sector": "Fintech", "Exchange": "NYSE", "Research Status": "Priority Research", "Priority": "High", "Market Cap USD": 1000000000, "Score Complete": True},
    ])
    result = filter_matching_universe(frame, query="risk", sectors=["Fintech"], exchanges=["NYSE"], complete_scores_only=True)
    assert result["Ticker"].tolist() == ["RSKD"]


def test_unknown_market_cap_is_not_removed_by_range_filter():
    frame = pd.DataFrame({"Ticker": ["AEHR", "RSKD"], "Market Cap USD": [pd.NA, 1000000000]})
    result = filter_matching_universe(frame, cap_min=500000000, cap_max=1500000000)
    assert set(result["Ticker"]) == {"AEHR", "RSKD"}


def test_score_is_not_published_without_evidence_for_every_category():
    categories = list(__import__("config.scoring_weights", fromlist=["SCORING_WEIGHTS"]).SCORING_WEIGHTS.items())
    rows = pd.DataFrame([
        {"Ticker": "RSKD", "Category": cat, "Weight (points)": weight, "Rating (0-5)": 4, "Evidence / rationale": "source" if i < 8 else ""}
        for i, (cat, weight) in enumerate(categories)
    ])
    result = build_matching_universe(pd.DataFrame([{"Ticker": "RSKD", "Company": "Riskified"}]), pd.DataFrame(), rows)
    assert pd.isna(result["Research Score /100"].iloc[0])
    assert result["Score Complete"].iloc[0] == False
