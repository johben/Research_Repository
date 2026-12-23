import pandas as pd

from services.issuer_validation_service import build_issuer_validation, validation_summary


def inputs():
    universe = pd.DataFrame([{"Ticker": "AAA", "Company": "Alpha"}, {"Ticker": "BBB", "Company": "Beta"}])
    profiles = pd.DataFrame([
        {"Ticker": "AAA", "Exchange": "NASDAQ", "Listing Status": "Active", "Country of Incorporation": "US", "Source URL": "https://example.com/a"},
        {"Ticker": "BBB", "Exchange": "LSE", "Listing Status": "Active", "Country of Incorporation": "GB", "Source URL": "https://example.com/b"},
    ])
    market = pd.DataFrame([
        {"Ticker": "AAA", "Market Cap USD": "500000000", "Market Cap As Of": "2026-12-22", "Market Data Source URL": "https://example.com/market"},
        {"Ticker": "BBB", "Market Cap USD": "50000000", "Market Cap As Of": "2026-12-22", "Market Data Source URL": "https://example.com/market"},
    ])
    return universe, profiles, market


def test_known_valid_issuer_is_eligible():
    result = build_issuer_validation(*inputs(), as_of="2026-12-23")
    assert result.loc[0, "Eligibility Status"] == "Eligible"


def test_known_exchange_outside_supported_set_is_ineligible():
    result = build_issuer_validation(*inputs(), as_of="2026-12-23")
    assert result.loc[1, "Eligibility Status"] == "Ineligible"


def test_missing_evidence_remains_pending_not_zero_or_eligible():
    universe = pd.DataFrame([{"Ticker": "RSKD", "Company": "Riskified"}])
    result = build_issuer_validation(universe, pd.DataFrame(), pd.DataFrame(), as_of="2026-12-23")
    assert result.loc[0, "Eligibility Status"] == "Pending"
    assert "Market capitalization missing" in result.loc[0, "Issues"]


def test_stale_market_cap_is_pending():
    universe, profiles, market = inputs()
    market.loc[0, "Market Cap As Of"] = "2026-01-01"
    result = build_issuer_validation(universe.iloc[[0]], profiles.iloc[[0]], market.iloc[[0]], as_of="2026-12-23")
    assert result.loc[0, "Eligibility Status"] == "Pending"


def test_market_cap_outside_range_is_ineligible():
    universe, profiles, market = inputs()
    market.loc[0, "Market Cap USD"] = "2500000000"
    result = build_issuer_validation(universe.iloc[[0]], profiles.iloc[[0]], market.iloc[[0]], as_of="2026-12-23")
    assert result.loc[0, "Eligibility Status"] == "Ineligible"


def test_summary_counts_are_explicit():
    frame = pd.DataFrame({"Eligibility Status": ["Eligible", "Pending", "Ineligible"]})
    assert validation_summary(frame) == {"total": 3, "eligible": 1, "pending": 1, "ineligible": 1}
