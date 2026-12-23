import pandas as pd
from types import SimpleNamespace

from services.research_intelligence_service import build_research_intelligence, build_comparison
from views.research_intelligence import _missing_domains, _queue_presentation


def _snapshot():
    universe = pd.DataFrame([
        {"Ticker":"RSKD","Company":"Riskified","Sector":"Fintech","Industry":"Fraud"},
        {"Ticker":"AEHR","Company":"Aehr Test Systems","Sector":"Semiconductors","Industry":"Test"},
    ])
    priority = pd.DataFrame([
        {"Ticker":"RSKD","Research Status":"Priority Research","Priority":"High"},
        {"Ticker":"AEHR","Research Status":"Initial screen","Priority":"Medium"},
    ])
    empty = pd.DataFrame()
    financials = pd.DataFrame([{"Ticker":"RSKD","Data As Of":"2026-09-30","Revenue Growth YoY %":"40.7","Gross Margin %":"42.8"}])
    market = pd.DataFrame([{"Ticker":"RSKD","Market Cap USD":"1420000000","Market Cap As Of":"2026-12-21","Market Data Source URL":"https://example.com"}])
    issuer = pd.DataFrame([{"Ticker":"RSKD","Legal Name":"Riskified Ltd.","Source URL":"https://example.com"}])
    tables = {
        "universe.csv":universe, "priority_research.csv":priority, "research_scores.csv":empty,
        "financial_metrics.csv":financials, "market_data.csv":market, "issuer_profiles.csv":issuer,
        "catalysts.csv":empty, "quarterly_review.csv":empty, "sources/source-register.csv":empty,
        "research_decisions.csv":empty,
    }
    return SimpleNamespace(table=lambda path: tables.get(path, pd.DataFrame()).copy(), theses={})


def test_research_queue_preserves_all_universe_rows_and_priority():
    queue, _ = build_research_intelligence(_snapshot())
    assert set(queue["Ticker"]) == {"RSKD", "AEHR"}
    assert queue.iloc[0]["Ticker"] == "RSKD"
    assert queue.iloc[0]["Research Coverage"] == "3/8"


def test_missing_evidence_is_not_converted_to_zero_or_score():
    queue, _ = build_research_intelligence(_snapshot())
    aehr = queue[queue["Ticker"] == "AEHR"].iloc[0]
    assert aehr["Final Score /100"] is None
    assert aehr["Score Complete"] == "No"
    assert "Financials" in aehr["Missing Evidence"]


def test_comparison_contains_only_selected_companies_and_n_a_for_missing():
    result = build_comparison(_snapshot(), ["RSKD", "AEHR"])
    assert "RSKD" in result.columns and "AEHR" in result.columns
    assert "N/A" in result["AEHR"].astype(str).tolist()


def test_queue_presentation_uses_compact_missing_domain_count():
    queue, _ = build_research_intelligence(_snapshot())
    view = _queue_presentation(queue)
    assert "Missing Evidence" not in view.columns
    assert view.loc[view["Ticker"] == "RSKD", "Missing Domains"].iloc[0] == 5
    assert view.loc[view["Ticker"] == "AEHR", "Missing Domains"].iloc[0] == 8


def test_missing_domain_detail_splits_domain_names():
    assert _missing_domains("Issuer profile, Market data, Source register") == [
        "Issuer profile", "Market data", "Source register"
    ]
