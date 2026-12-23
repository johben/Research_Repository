from __future__ import annotations

import pandas as pd

US_EXCHANGES = {"NASDAQ", "NYSE", "NYSE AMERICAN"}
ACTIVE_LISTING_STATUSES = {"active", "listed", "trading"}
CAP_MIN_USD = 100_000_000
CAP_MAX_USD = 2_000_000_000
DEFAULT_MAX_MARKET_DATA_AGE_DAYS = 90
DEFAULT_MAX_ISSUER_EVIDENCE_AGE_DAYS = 365


def _clean(frame: pd.DataFrame | None) -> pd.DataFrame:
    result = pd.DataFrame() if frame is None else frame.copy()
    result.columns = [str(c).lstrip("\ufeff").strip() for c in result.columns]
    return result


def _text(value) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()


def _date(value) -> pd.Timestamp | None:
    parsed = pd.to_datetime(value, errors="coerce", utc=True)
    if pd.isna(parsed):
        return None
    return parsed.tz_convert(None).normalize()


def _number(value):
    parsed = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    return None if pd.isna(parsed) else float(parsed)


def _merge_evidence(universe: pd.DataFrame, profiles: pd.DataFrame, market: pd.DataFrame) -> tuple[pd.DataFrame, set[str], set[str]]:
    base = _clean(universe)
    if "Ticker" not in base:
        return pd.DataFrame(), set(), set()
    base["Ticker"] = base["Ticker"].map(lambda x: _text(x).upper())
    base = base[base["Ticker"].ne("")].drop_duplicates("Ticker").copy()

    profile = _clean(profiles)
    profile_duplicates: set[str] = set()
    if "Ticker" in profile:
        profile["Ticker"] = profile["Ticker"].map(lambda x: _text(x).upper())
        profile_duplicates = set(profile.loc[profile["Ticker"].duplicated(keep=False), "Ticker"])
        profile = profile.drop_duplicates("Ticker", keep="last")
        columns = ["Ticker", "Legal Name", "Exchange", "Country of Incorporation", "Listing Status",
                   "Security Type", "Last Verified", "Source URL", "Source Type"]
        columns = [c for c in columns if c in profile]
        base = base.merge(profile[columns], on="Ticker", how="left", suffixes=("", "_profile"))
        for column in columns:
            if column == "Ticker":
                continue
            alternate = f"{column}_profile"
            if alternate in base:
                if column in base:
                    missing = base[column].map(lambda x: _text(x) == "")
                    base.loc[missing, column] = base.loc[missing, alternate]
                else:
                    base[column] = base[alternate]
                base = base.drop(columns=[alternate])

    market_frame = _clean(market)
    market_duplicates: set[str] = set()
    if "Ticker" in market_frame:
        market_frame["Ticker"] = market_frame["Ticker"].map(lambda x: _text(x).upper())
        market_duplicates = set(market_frame.loc[market_frame["Ticker"].duplicated(keep=False), "Ticker"])
        market_frame = market_frame.drop_duplicates("Ticker", keep="last")
        columns = ["Ticker", "Market Cap USD", "Market Cap As Of", "ADV USD", "ADV As Of",
                   "Price USD", "Price As Of", "Shares Outstanding", "Float Shares",
                   "Market Data Source URL", "Market Data Source Type"]
        columns = [c for c in columns if c in market_frame]
        base = base.merge(market_frame[columns], on="Ticker", how="left", suffixes=("", "_market"))
        for column in columns:
            if column == "Ticker":
                continue
            alternate = f"{column}_market"
            if alternate in base:
                if column in base:
                    missing = base[column].map(lambda x: _text(x) == "")
                    base.loc[missing, column] = base.loc[missing, alternate]
                else:
                    base[column] = base[alternate]
                base = base.drop(columns=[alternate])
    return base, profile_duplicates, market_duplicates


def build_issuer_validation(
    universe: pd.DataFrame,
    issuer_profiles: pd.DataFrame,
    market_data: pd.DataFrame,
    *,
    as_of: str | None = None,
    max_market_data_age_days: int = DEFAULT_MAX_MARKET_DATA_AGE_DAYS,
    max_issuer_evidence_age_days: int = DEFAULT_MAX_ISSUER_EVIDENCE_AGE_DAYS,
    min_adv_usd: float | None = None,
) -> pd.DataFrame:
    """Evaluate issuer and market evidence independently; unknown/stale evidence stays Pending."""
    base, profile_duplicates, market_duplicates = _merge_evidence(universe, issuer_profiles, market_data)
    columns = [
        "Ticker", "Company", "Legal Name", "Exchange", "Exchange Check", "Listing Status", "Listing Check",
        "Country of Incorporation", "Country Evidence Note", "Market Cap USD", "Market Cap As Of", "Market Cap Check",
        "ADV USD", "ADV As Of", "Liquidity Check", "Issuer Evidence Status", "Issuer Last Verified",
        "Issuer Source URL", "Issuer Source Type", "Market Data Evidence Status", "Market Data Source URL",
        "Market Data Source Type", "Source Coverage", "Validation Status", "Eligibility Status", "Issues",
    ]
    if base.empty:
        return pd.DataFrame(columns=columns)

    today = _date(as_of) if as_of else pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    rows = []
    for _, row in base.iterrows():
        ticker = _text(row.get("Ticker")).upper()
        blockers: list[str] = []
        pending: list[str] = []

        exchange = _text(row.get("Exchange")).upper()
        if not exchange:
            exchange_check = "Pending"
            pending.append("Exchange not verified")
        elif exchange not in US_EXCHANGES:
            exchange_check = "Fail"
            blockers.append(f"Exchange outside supported US listing set: {exchange}")
        else:
            exchange_check = "Pass"

        listing = _text(row.get("Listing Status"))
        if not listing:
            listing_check = "Pending"
            pending.append("Listing status not verified")
        elif listing.casefold() not in ACTIVE_LISTING_STATUSES:
            listing_check = "Fail"
            blockers.append(f"Listing status is {listing}")
        else:
            listing_check = "Pass"

        issuer_url = _text(row.get("Source URL"))
        issuer_source_type = _text(row.get("Source Type"))
        issuer_verified = _date(row.get("Last Verified"))
        issuer_evidence_issues = []
        if not issuer_url:
            issuer_evidence_issues.append("Issuer source URL missing")
        if not issuer_source_type:
            issuer_evidence_issues.append("Issuer source type missing")
        if issuer_verified is None:
            issuer_evidence_issues.append("Issuer last-verified date missing")
        elif (today - issuer_verified).days < 0:
            issuer_evidence_issues.append("Issuer last-verified date is in the future")
        elif (today - issuer_verified).days > max_issuer_evidence_age_days:
            issuer_evidence_issues.append("Issuer evidence is stale")
        if ticker in profile_duplicates:
            issuer_evidence_issues.append("Duplicate issuer-profile rows; latest row used")
        pending.extend(issuer_evidence_issues)
        issuer_evidence_status = "Verified" if not issuer_evidence_issues else "Needs evidence"

        cap = _number(row.get("Market Cap USD"))
        cap_date = _date(row.get("Market Cap As Of"))
        market_url = _text(row.get("Market Data Source URL"))
        market_source_type = _text(row.get("Market Data Source Type"))
        market_issues = []
        if not market_url:
            market_issues.append("Market-data source URL missing")
        if not market_source_type:
            market_issues.append("Market-data source type missing")
        if cap is None:
            market_issues.append("Market capitalization missing")
        if cap_date is None:
            market_issues.append("Market-cap as-of date missing")
        elif (today - cap_date).days < 0:
            market_issues.append("Market-cap as-of date is in the future")
        elif (today - cap_date).days > max_market_data_age_days:
            market_issues.append("Market-cap observation is stale")
        if ticker in market_duplicates:
            market_issues.append("Duplicate market-data rows; latest row used")
        if market_issues:
            pending.extend(market_issues)
        market_evidence_status = "Verified" if not market_issues else "Needs evidence"

        if cap is not None:
            if cap < CAP_MIN_USD or cap > CAP_MAX_USD:
                market_cap_check = "Fail"
                blockers.append("Market capitalization outside USD 100M–2B target")
            elif cap_date is not None and (today - cap_date).days >= 0 and (today - cap_date).days <= max_market_data_age_days:
                market_cap_check = "Pass"
            else:
                market_cap_check = "Pending"
        else:
            market_cap_check = "Pending"

        adv = _number(row.get("ADV USD"))
        adv_date = _date(row.get("ADV As Of"))
        if min_adv_usd is None:
            liquidity_check = "Informational"
        elif adv is None:
            liquidity_check = "Pending"
            pending.append("Average daily dollar volume missing; liquidity threshold configured")
        elif adv < min_adv_usd:
            liquidity_check = "Fail"
            blockers.append("Average daily dollar volume below configured threshold")
        else:
            liquidity_check = "Pass"

        country = _text(row.get("Country of Incorporation")) or "N/A"
        if country == "N/A":
            # Informational only: never blocks eligibility.
            country_note = "Country of incorporation not verified (informational)"
        else:
            country_note = ""

        if blockers:
            eligibility = "Ineligible"
        elif pending:
            eligibility = "Pending"
        else:
            eligibility = "Eligible"

        rows.append({
            "Ticker": ticker,
            "Company": _text(row.get("Company")),
            "Legal Name": _text(row.get("Legal Name")) or "N/A",
            "Exchange": exchange or "N/A",
            "Exchange Check": exchange_check,
            "Listing Status": listing or "N/A",
            "Listing Check": listing_check,
            "Country of Incorporation": country,
            "Country Evidence Note": country_note or "Recorded",
            "Market Cap USD": cap,
            "Market Cap As Of": cap_date.date().isoformat() if cap_date is not None else "N/A",
            "Market Cap Check": market_cap_check,
            "ADV USD": adv,
            "ADV As Of": adv_date.date().isoformat() if adv_date is not None else "N/A",
            "Liquidity Check": liquidity_check,
            "Issuer Evidence Status": issuer_evidence_status,
            "Issuer Last Verified": issuer_verified.date().isoformat() if issuer_verified is not None else "N/A",
            "Issuer Source URL": issuer_url or "N/A",
            "Issuer Source Type": issuer_source_type or "N/A",
            "Market Data Evidence Status": market_evidence_status,
            "Market Data Source URL": market_url or "N/A",
            "Market Data Source Type": market_source_type or "N/A",
            "Source Coverage": "Complete" if issuer_evidence_status == "Verified" and market_evidence_status == "Verified" else "Incomplete",
            "Validation Status": "Validated" if not blockers and not pending else "Needs review",
            "Eligibility Status": eligibility,
            "Issues": "; ".join(blockers + pending),
        })
    return pd.DataFrame(rows)


def validation_summary(frame: pd.DataFrame) -> dict[str, int]:
    if frame.empty:
        return {"total": 0, "eligible": 0, "pending": 0, "ineligible": 0}
    counts = frame["Eligibility Status"].value_counts()
    return {
        "total": int(len(frame)),
        "eligible": int(counts.get("Eligible", 0)),
        "pending": int(counts.get("Pending", 0)),
        "ineligible": int(counts.get("Ineligible", 0)),
    }
