from __future__ import annotations
import streamlit as st
from config.settings import get_settings
from pages import overview, research_pipeline, scoring_matrix, company_deep_dive, catalysts_events, research_monitoring
from services.repository_loader import RepositoryLoader

st.set_page_config(page_title="Next 10-Bagger Research", page_icon="📈", layout="wide")
settings=get_settings()
with st.sidebar:
    st.title("Next 10-Bagger")
    st.caption("Local research intelligence · GitHub source of truth")
    page=st.radio("Research modules",["Executive Overview","Research Pipeline","Scoring Matrix","Company Deep Dive","Catalysts & Events","Research Monitoring"])
    st.divider()
    st.caption(f"Repository: {settings.repository}")
    st.caption(f"Branch: {settings.branch}")
    if st.button("↻ Refresh repository data",use_container_width=True):
        RepositoryLoader.clear_cache()
        st.rerun()
try:
    snapshot=RepositoryLoader(settings).load()
except Exception as exc:
    st.error("Unable to load the research repository.")
    st.exception(exc)
    st.info("Check network access, repository visibility, branch and GitHub token.")
    st.stop()
with st.sidebar:
    st.success(f"Connected · {snapshot.commit_sha[:8]}")
    st.caption(f"Loaded: {snapshot.loaded_at:%Y-%m-%d %H:%M:%S UTC}")
ROUTES={"Executive Overview":overview.render,"Research Pipeline":research_pipeline.render,"Scoring Matrix":scoring_matrix.render,"Company Deep Dive":company_deep_dive.render,"Catalysts & Events":catalysts_events.render,"Research Monitoring":research_monitoring.render}
ROUTES[page](snapshot)
