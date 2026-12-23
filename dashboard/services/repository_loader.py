from __future__ import annotations
from datetime import datetime,timezone
from io import StringIO
import os
import pandas as pd
import streamlit as st
import yaml
from config.settings import Settings
from models.repository import RepositorySnapshot
from services.github_client import GitHubClient
from services.validation_service import validate_tables

DATASETS=("universe.csv","watchlist.csv","priority_research.csv","research_scores.csv","financial_metrics.csv","quarterly_review.csv","catalysts.csv","ipo_tracker.csv","rejected.csv","sources/source-register.csv")

class RepositoryLoader:
    def __init__(self,settings:Settings): self.settings=settings
    @staticmethod
    def clear_cache(): _load_snapshot.clear()
    def load(self)->RepositorySnapshot:
        s=self.settings
        return _load_snapshot(s.repository,s.branch,s.github_token or "",s.cache_ttl_seconds,s.request_timeout_seconds)

@st.cache_data(ttl=int(os.getenv("CACHE_TTL_SECONDS","300")),show_spinner=False,max_entries=4)
def _load_snapshot(repository:str,branch:str,token:str,ttl:int,timeout:int)->RepositorySnapshot:
    client=GitHubClient(repository,branch,token or None,timeout)
    commit=client.get_commit_sha()
    tables={}
    for path in DATASETS:
        try: tables[path]=pd.read_csv(StringIO(client.get_text(path)),dtype=str,keep_default_na=False)
        except Exception as exc:
            tables[path]=pd.DataFrame()
            if path in {"universe.csv","research_scores.csv"}:
                raise RuntimeError(f"Unable to load required dataset {path}: {exc}") from exc
    profiles={}; theses={}
    for item in client.get_tree(commit):
        path=item.get("path","")
        if path.startswith("companies/") and path.endswith("/company.yaml"):
            ticker=path.split("/")[1]; profiles[ticker]=yaml.safe_load(client.get_text(path)) or {}
        elif path.startswith("companies/") and path.endswith("/thesis.md"):
            ticker=path.split("/")[1]; theses[ticker]=client.get_text(path)
    return RepositorySnapshot(tables,profiles,theses,commit,datetime.now(timezone.utc),validate_tables(tables))
