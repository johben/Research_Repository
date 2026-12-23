from __future__ import annotations
import streamlit as st
from config.settings import get_settings
from views import overview, research_pipeline, scoring_matrix, company_deep_dive, catalysts_events, research_monitoring, matching_companies, universe_validation, research_intelligence
from services.repository_loader import RepositoryLoader

st.set_page_config(page_title="Next 10-Bagger Research", page_icon="📈", layout="wide")
settings=get_settings()
ROUTES={"Executive Overview":overview.render,"Research Pipeline":research_pipeline.render,"Scoring Matrix":scoring_matrix.render,"Company Deep Dive":company_deep_dive.render,"Catalysts & Events":catalysts_events.render,"Research Monitoring":research_monitoring.render,"Matching Companies":matching_companies.render,"Universe Validation":universe_validation.render,"Research Intelligence":research_intelligence.render}
with st.sidebar:
    st.title("Next 10-Bagger")
    st.caption("Local research intelligence · GitHub source of truth")
    page=st.radio("Research modules",list(ROUTES),label_visibility="collapsed")
    st.divider()
    st.caption(f"Repository: {settings.repository}")
    st.caption(f"Branch: {settings.branch}")
    if st.button("↻ Refresh repository data",width="stretch"):
        RepositoryLoader.clear_cache(); st.rerun()
try:
    snapshot=RepositoryLoader(settings).load()
except Exception as exc:
    st.error("Unable to load the research repository."); st.exception(exc); st.stop()
with st.sidebar:
    st.success(f"Connected · {snapshot.commit_sha[:8]}")
    st.caption(f"Loaded: {snapshot.loaded_at:%Y-%m-%d %H:%M:%S UTC}")
ROUTES[page](snapshot)
