import pandas as pd

from services.issuer_validation_service import build_issuer_validation, validation_summary


def inputs():
    universe = pd.DataFrame([{"Ticker": "AAA", "Company": "Alpha"}, {"Ticker": "BBB", "Company": "Beta"}])
    profiles = pd.DataFrame([
        {"Ticker": "AAA", "Legal Name": "Alpha Inc.", "Exchange": "NASDAQ", "Listing Status": "Active",
         "Country of Incorporation": "US", "Last Verified": "2026-12-22", "Source URL": "https://example.com/a",
         "Source Type": "SEC filing"},
        {"Ticker": "BBB", "Exchange": "LSE", "Listing Status": "Active", "Country of Incorporation": "GB",
         "Last Verified": "2026-12-22", "Source URL": "https://example.com/b", "Source Type": "Exchange"},
    ])
    market = pd.DataFrame([
        {"Ticker": "AAA", "Market Cap USD": "500000000", "Market Cap As Of": "2026-12-22",
         "Market Data Source URL": "https://example.com/market", "Market Data Source Type": "Market data provider"},
        {"Ticker": "BBB", "Market Cap USD": "50000000", "Market Cap As Of": "2026-12-22",
         "Market Data Source URL": "https://example.com/market", "Market Data Source Type": "Market data provider"},
    ])
    return universe, profiles, market


def test_known_valid_issuer_is_eligible():
    result = build_issuer_validation(*inputs(), as_of="2026-12-23")
    assert result.loc[0, "Eligibility Status"] == "Eligible"
    assert result.loc[0, "Source Coverage"] == "Complete"
    assert result.loc[0, "Exchange Check"] == "Pass"
    assert result.loc[0, "Market Cap Check"] == "Pass"


def test_known_exchange_outside_supported_set_is_ineligible():
    result = build_issuer_validation(*inputs(), as_of="2026-12-23")
    assert result.loc[1, "Eligibility Status"] == "Ineligible"


def test_missing_evidence_remains_pending_not_zero_or_eligible():
    universe = pd.DataFrame([{"Ticker": "RSKD", "Company": "Riskified"}])
    result = build_issuer_validation(universe, pd.DataFrame(), pd.DataFrame(), as_of="2026-12-23")
    assert result.loc[0, "Eligibility Status"] == "Pending"
    assert "Market capitalization missing" in result.loc[0, "Issues"]
    assert result.loc[0, "Source Coverage"] == "Incomplete"


def test_stale_market_cap_is_pending():
    universe, profiles, market = inputs()
    market.loc[0, "Market Cap As Of"] = "2026-01-01"
    result = build_issuer_validation(universe.iloc[[0]], profiles.iloc[[0]], market.iloc[[0]], as_of="2026-12-23")
    assert result.loc[0, "Eligibility Status"] == "Pending"
    assert "Market-cap observation is stale" in result.loc[0, "Issues"]


def test_market_cap_outside_range_is_ineligible():
    universe, profiles, market = inputs()
    market.loc[0, "Market Cap USD"] = "2500000000"
    result = build_issuer_validation(universe.iloc[[0]], profiles.iloc[[0]], market.iloc[[0]], as_of="2026-12-23")
    assert result.loc[0, "Eligibility Status"] == "Ineligible"


def test_missing_market_source_does_not_get_covered_by_issuer_source():
    universe, profiles, market = inputs()
    market.loc[0, "Market Data Source URL"] = ""
    result = build_issuer_validation(universe.iloc[[0]], profiles.iloc[[0]], market.iloc[[0]], as_of="2026-12-23")
    assert result.loc[0, "Eligibility Status"] == "Pending"
    assert result.loc[0, "Market Data Evidence Status"] == "Needs evidence"


def test_stale_issuer_evidence_is_pending():
    universe, profiles, market = inputs()
    profiles.loc[0, "Last Verified"] = "2025-01-01"
    result = build_issuer_validation(universe.iloc[[0]], profiles.iloc[[0]], market.iloc[[0]], as_of="2026-12-23")
    assert result.loc[0, "Issuer Evidence Status"] == "Needs evidence"
    assert "Issuer evidence is stale" in result.loc[0, "Issues"]


def test_future_market_date_is_pending():
    universe, profiles, market = inputs()
    market.loc[0, "Market Cap As Of"] = "2027-01-01"
    result = build_issuer_validation(universe.iloc[[0]], profiles.iloc[[0]], market.iloc[[0]], as_of="2026-12-23")
    assert result.loc[0, "Eligibility Status"] == "Pending"
    assert "Market-cap as-of date is in the future" in result.loc[0, "Issues"]


def test_country_is_informational_not_a_hard_exclusion():
    universe, profiles, market = inputs()
    profiles.loc[0, "Country of Incorporation"] = "Israel"
    result = build_issuer_validation(universe.iloc[[0]], profiles.iloc[[0]], market.iloc[[0]], as_of="2026-12-23")
    assert result.loc[0, "Eligibility Status"] == "Eligible"


def test_duplicate_evidence_rows_are_flagged():
    universe, profiles, market = inputs()
    profiles = pd.concat([profiles.iloc[[0]], profiles.iloc[[0]]], ignore_index=True)
    result = build_issuer_validation(universe.iloc[[0]], profiles, market.iloc[[0]], as_of="2026-12-23")
    assert result.loc[0, "Eligibility Status"] == "Pending"
    assert "Duplicate issuer-profile rows" in result.loc[0, "Issues"]


def test_optional_liquidity_threshold_is_explicit():
    universe, profiles, market = inputs()
    market.loc[0, "ADV USD"] = "1000"
    result = build_issuer_validation(universe.iloc[[0]], profiles.iloc[[0]], market.iloc[[0]], as_of="2026-12-23", min_adv_usd=5000)
    assert result.loc[0, "Eligibility Status"] == "Ineligible"
    assert result.loc[0, "Liquidity Check"] == "Fail"


def test_summary_counts_are_explicit():
    frame = pd.DataFrame({"Eligibility Status": ["Eligible", "Pending", "Ineligible"]})
    assert validation_summary(frame) == {"total": 3, "eligible": 1, "pending": 1, "ineligible": 1}


def test_missing_country_of_incorporation_is_informational_only():
    universe, profiles, market = inputs()
    profiles.loc[0, "Country of Incorporation"] = ""
    result = build_issuer_validation(universe.iloc[[0]], profiles.iloc[[0]], market.iloc[[0]], as_of="2026-12-23")
    assert result.loc[0, "Eligibility Status"] == "Eligible"
    assert result.loc[0, "Country of Incorporation"] == "N/A"
