from __future__ import annotations

import pandas as pd
from config.scoring_weights import SCORING_WEIGHTS


def _clean_columns(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    result.columns = [str(column).replace("\ufeff", "").strip() for column in result.columns]
    return result


def _numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series.astype(str).str.replace(",", "", regex=False).str.replace("$", "", regex=False).str.replace("%", "", regex=False).replace({"": pd.NA, "nan": pd.NA}), errors="coerce")


def build_matching_universe(
    universe: pd.DataFrame,
    priority: pd.DataFrame,
    scores: pd.DataFrame,
) -> pd.DataFrame:
    """Combine discovery universe, priority metadata and evidence-complete scores."""
    base = _clean_columns(universe)
    if base.empty or "Ticker" not in base.columns:
        return pd.DataFrame()
    base["Ticker"] = base["Ticker"].astype(str).str.strip().str.upper()
    base = base[base["Ticker"].ne("")].drop_duplicates("Ticker", keep="first")

    if not priority.empty and "Ticker" in priority.columns:
        enrich = _clean_columns(priority)
        enrich["Ticker"] = enrich["Ticker"].astype(str).str.strip().str.upper()
        keep = [c for c in [
            "Ticker", "Company", "Research Status", "Priority", "Sector", "Industry",
            "Preliminary Rank", "Bull Hypothesis", "Bear Hypothesis",
            "Key Diligence Question", "Next Action",
        ] if c in enrich.columns]
        enrich = enrich[keep].drop_duplicates("Ticker", keep="first")
        base = base.merge(enrich, on="Ticker", how="left", validate="one_to_one", suffixes=("", "_priority"))
        # Priority research metadata enriches missing discovery-universe fields.
        for column in keep:
            if column == "Ticker":
                continue
            priority_column = f"{column}_priority"
            if priority_column in base.columns:
                if column in base.columns:
                    current = base[column]
                    missing = current.isna() | current.astype(str).str.strip().str.lower().isin(
                        ["", "nan", "none", "unranked", "universe - preliminary"]
                    )
                    base.loc[missing, column] = base.loc[missing, priority_column]
                else:
                    base[column] = base[priority_column]
                base = base.drop(columns=[priority_column])

    score_rows = _clean_columns(scores)
    score_map = {}
    if not score_rows.empty and {"Ticker", "Category", "Weight (points)", "Rating (0-5)"}.issubset(score_rows.columns):
        score_rows["Ticker"] = score_rows["Ticker"].astype(str).str.strip().str.upper()
        evidence_col = "Evidence / rationale" if "Evidence / rationale" in score_rows.columns else "Evidence"
        for ticker, rows in score_rows.groupby("Ticker"):
            completed = {}
            for _, item in rows.iterrows():
                category = str(item.get("Category", "")).strip()
                if category not in SCORING_WEIGHTS or category in completed:
                    continue
                try:
                    weight = float(item.get("Weight (points)", ""))
                    rating = float(item.get("Rating (0-5)", ""))
                except (TypeError, ValueError):
                    continue
                evidence = str(item.get(evidence_col, "")).strip()
                source = str(item.get("Source URL", "")).strip()
                if weight != SCORING_WEIGHTS[category] or not 0 <= rating <= 5 or not (evidence or source):
                    continue
                completed[category] = rating
            coverage = sum(SCORING_WEIGHTS[k] for k in completed)
            complete = set(completed) == set(SCORING_WEIGHTS) and coverage == 100
            final = sum(completed[k] * SCORING_WEIGHTS[k] / 5 for k in SCORING_WEIGHTS) if complete else pd.NA
            score_map[ticker] = {"Evidence Coverage %": coverage, "Research Score /100": final, "Score Complete": complete}

    if score_map:
        score_frame = pd.DataFrame([{"Ticker": ticker, **values} for ticker, values in score_map.items()])
        base = base.merge(score_frame, on="Ticker", how="left", validate="one_to_one")
    else:
        base["Evidence Coverage %"] = 0
        base["Research Score /100"] = pd.NA
        base["Score Complete"] = False

    for column in ["Market Cap USD", "ADV USD", "Revenue Growth YoY %", "Gross Margin %", "FCF Margin %", "Cash Runway Years", "Insider Ownership %", "Institutional Ownership %"]:
        if column in base.columns:
            base[column] = _numeric(base[column])
    return base


def filter_matching_universe(
    frame: pd.DataFrame,
    query: str = "",
    sectors: list[str] | None = None,
    exchanges: list[str] | None = None,
    statuses: list[str] | None = None,
    priorities: list[str] | None = None,
    cap_min: float | None = None,
    cap_max: float | None = None,
    complete_scores_only: bool = False,
) -> pd.DataFrame:
    result = frame.copy()
    if query.strip():
        q = query.strip().lower()
        searchable = [c for c in ["Ticker", "Company", "Industry", "Sector", "Exchange", "Country"] if c in result.columns]
        mask = result[searchable].fillna("").astype(str).apply(lambda col: col.str.lower().str.contains(q, regex=False)).any(axis=1)
        result = result[mask]
    for column, selected in [("Sector", sectors), ("Exchange", exchanges), ("Research Status", statuses), ("Priority", priorities)]:
        if selected and column in result.columns:
            result = result[result[column].fillna("").astype(str).isin(selected)]
    if cap_min is not None and "Market Cap USD" in result.columns:
        result = result[result["Market Cap USD"].isna() | result["Market Cap USD"].ge(cap_min)]
    if cap_max is not None and "Market Cap USD" in result.columns:
        result = result[result["Market Cap USD"].isna() | result["Market Cap USD"].le(cap_max)]
    if complete_scores_only and "Score Complete" in result.columns:
        result = result[result["Score Complete"].fillna(False).astype(bool)]
    return result
