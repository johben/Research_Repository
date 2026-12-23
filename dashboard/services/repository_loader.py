from __future__ import annotations
from datetime import datetime, timezone
from io import StringIO
import os
import pandas as pd
import streamlit as st
import yaml
from config.settings import Settings
from models.repository import RepositorySnapshot
from services.github_client import GitHubClient
from services.validation_service import validate_tables

DATASETS = (
    "universe.csv", "watchlist.csv", "priority_research.csv", "research_scores.csv",
    "financial_metrics.csv", "technical_metrics.csv", "quarterly_review.csv", "catalysts.csv", "ipo_tracker.csv",
    "rejected.csv", "sources/source-register.csv", "issuer_profiles.csv", "market_data.csv",
    "research_decisions.csv",
)
COMPANY_CSV_FILES = {"financials.csv", "catalysts.csv", "sources.csv"}
COMPANY_YAML_FILES = {"company.yaml", "valuation.yaml"}
COMPANY_TEXT_FILES = {"thesis.md", "risks.md"}

class RepositoryLoader:
    def __init__(self, settings: Settings):
        self.settings = settings

    @staticmethod
    def clear_cache():
        _load_snapshot.clear()

    def load(self) -> RepositorySnapshot:
        s = self.settings
        return _load_snapshot(
            s.repository, s.branch, s.github_token or "",
            s.cache_ttl_seconds, s.request_timeout_seconds,
        )

@st.cache_data(ttl=int(os.getenv("CACHE_TTL_SECONDS", "300")), show_spinner=False, max_entries=4)
def _load_snapshot(repository: str, branch: str, token: str, ttl: int, timeout: int) -> RepositorySnapshot:
    client = GitHubClient(repository, branch, token or None, timeout)
    commit = client.get_commit_sha()
    tables = {}
    for path in DATASETS:
        try:
            tables[path] = pd.read_csv(StringIO(client.get_text(path)), dtype=str, keep_default_na=False)
        except Exception as exc:
            tables[path] = pd.DataFrame()
            if path in {"universe.csv", "research_scores.csv"}:
                raise RuntimeError(f"Unable to load required dataset {path}: {exc}") from exc

    profiles, theses, company_documents = {}, {}, {}
    for item in client.get_tree(commit):
        path = item.get("path", "")
        parts = path.split("/")
        if len(parts) != 3 or parts[0] != "companies":
            continue
        ticker, filename = parts[1], parts[2]
        if filename not in COMPANY_CSV_FILES | COMPANY_YAML_FILES | COMPANY_TEXT_FILES:
            continue
        raw = client.get_text(path)
        company_documents.setdefault(ticker, {})
        if filename in COMPANY_CSV_FILES:
            parsed = pd.read_csv(StringIO(raw), dtype=str, keep_default_na=False)
            company_documents[ticker][filename] = parsed
        elif filename in COMPANY_YAML_FILES:
            parsed = yaml.safe_load(raw) or {}
            company_documents[ticker][filename] = parsed
            if filename == "company.yaml":
                profiles[ticker] = parsed
        else:
            company_documents[ticker][filename] = raw
            if filename == "thesis.md":
                theses[ticker] = raw

    return RepositorySnapshot(
        tables=tables, profiles=profiles, theses=theses,
        commit_sha=commit, loaded_at=datetime.now(timezone.utc),
        validation_issues=validate_tables(tables),
        company_documents=company_documents,
    )
