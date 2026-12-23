from __future__ import annotations

import pandas as pd

US_EXCHANGES = {"NASDAQ", "NYSE", "NYSE AMERICAN"}
CAP_MIN_USD = 100_000_000
CAP_MAX_USD = 2_000_000_000


def _clean(frame: pd.DataFrame | None) -> pd.DataFrame:
    result = pd.DataFrame() if frame is None else frame.copy()
    result.columns = [str(c).replace("\\ufeff", "").strip() for c in result.columns]
    return result


def _text(value) -> str:
    if pd.isna(value):
        return ""
    return str(value).strip()


def _merge_market_data(base: pd.DataFrame, market: pd.DataFrame) -> pd.DataFrame:
    if "Ticker" not in market:
        return base
    market["Ticker"] = market["Ticker"].map(lambda x: _text(x).upper())
    market = market.drop_duplicates("Ticker")
    cols = [c for c in ["Ticker", "Market Cap USD", "Market Cap As Of", "ADV USD", "ADV As Of", "Market Data Source URL", "Market Data Source Type"] if c in market]
    result = base.merge(market[cols], on="Ticker", how="left", suffixes=("", "_market"))
    for column in cols:
        if column == "Ticker":
            continue
        alternate = f"{column}_market"
        if alternate in result:
            if column in result:
                missing = result[column].map(lambda x: _text(x) == "")
                result.loc[missing, column] = result.loc[missing, alternate]
            else:
                result[column] = result[alternate]
            result = result.drop(columns=[alternate])
    return result


def build_issuer_validation(
    universe: pd.DataFrame,
    issuer_profiles: pd.DataFrame,
    market_data: pd.DataFrame,
    *,
    as_of: str | None = None,
    max_market_data_age_days: int = 90,
    min_adv_usd: float | None = None,
) -> pd.DataFrame:
    """Evaluate known issuer facts. Unknown or stale evidence remains Pending."""
    base = _clean(universe)
    if "Ticker" not in base:
        return pd.DataFrame(columns=["Ticker", "Validation Status", "Eligibility Status", "Issues"])
    base["Ticker"] = base["Ticker"].map(lambda x: _text(x).upper())
    base = base[base["Ticker"].ne("")].drop_duplicates("Ticker").copy()

    profiles = _clean(issuer_profiles)
    if "Ticker" in profiles:
        profiles["Ticker"] = profiles["Ticker"].map(lambda x: _text(x).upper())
        profiles = profiles.drop_duplicates("Ticker")
        cols = [c for c in ["Ticker", "Legal Name", "Exchange", "Country of Incorporation", "Listing Status", "Security Type", "Last Verified", "Source URL", "Source Type"] if c in profiles]
        base = base.merge(profiles[cols], on="Ticker", how="left", suffixes=("", "_profile"))
        for column in cols:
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

    base = _merge_market_data(base, _clean(market_data))
    today = pd.Timestamp(as_of).normalize() if as_of else pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    rows = []
    for _, row in base.iterrows():
        blockers, pending = [], []
        ticker = _text(row.get("Ticker")).upper()
        exchange = _text(row.get("Exchange")).upper()
        listing = _text(row.get("Listing Status")).lower()
        if not exchange:
            pending.append("Exchange not verified")
        elif exchange not in US_EXCHANGES:
            blockers.append(f"Exchange outside supported US listing set: {exchange}")
        if not listing:
            pending.append("Listing status not verified")
        elif listing not in {"active", "listed", "trading"}:
            blockers.append(f"Listing status is {listing}")
        cap = pd.to_numeric(pd.Series([row.get("Market Cap USD")]), errors="coerce").iloc[0]
        cap_asof = pd.to_datetime(row.get("Market Cap As Of"), errors="coerce")
        if pd.isna(cap):
            pending.append("Market capitalization missing")
        else:
            if cap < CAP_MIN_USD or cap > CAP_MAX_USD:
                blockers.append("Market capitalization outside USD 100M–2B target")
            if pd.isna(cap_asof):
                pending.append("Market-cap as-of date missing")
            elif (today - cap_asof.normalize()).days > max_market_data_age_days:
                pending.append("Market-cap observation is stale")
        adv = pd.to_numeric(pd.Series([row.get("ADV USD")]), errors="coerce").iloc[0]
        if min_adv_usd is not None:
            if pd.isna(adv):
                pending.append("Average daily dollar volume missing; liquidity threshold configured")
            elif adv < min_adv_usd:
                blockers.append("Average daily dollar volume below configured threshold")
        if not _text(row.get("Source URL")) and not _text(row.get("Market Data Source URL")):
            pending.append("No issuer or market-data source URL recorded")
        status = "Ineligible" if blockers else ("Pending" if pending else "Eligible")
        rows.append({
            "Ticker": ticker,
            "Company": _text(row.get("Company")),
            "Exchange": exchange or "N/A",
            "Listing Status": _text(row.get("Listing Status")) or "N/A",
            "Country of Incorporation": _text(row.get("Country of Incorporation")) or "N/A",
            "Market Cap USD": cap,
            "Market Cap As Of": _text(row.get("Market Cap As Of")) or "N/A",
            "ADV USD": adv,
            "Validation Status": "Needs review" if blockers or pending else "Validated",
            "Eligibility Status": status,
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
