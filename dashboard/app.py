from __future__ import annotations
import os
from datetime import datetime, timezone
from io import StringIO
import requests, pandas as pd, streamlit as st, yaml

st.set_page_config(page_title="Next 10-Bagger Research",page_icon="📈",layout="wide")
REPO=os.getenv("GITHUB_REPOSITORY","johben/Research_Repository")
BRANCH=os.getenv("GITHUB_BRANCH","main")
TTL=int(os.getenv("CACHE_TTL_SECONDS","300"))
CSV=["universe.csv","watchlist.csv","priority_research.csv","research_scores.csv","financial_metrics.csv","quarterly_review.csv","catalysts.csv","ipo_tracker.csv","rejected.csv","sources/source-register.csv"]
WEIGHTS={"TAM & Structural Growth":15,"Revenue Growth & Durability":15,"Unit Economics & Margin Potential":12,"Competitive Moat & Differentiation":15,"Management & Governance":10,"Balance Sheet, Cash Runway & Dilution":10,"Valuation & Asymmetry":10,"Catalysts & Execution":5,"Market Structure, Float & Institutional Neglect":8}
@st.cache_data(ttl=TTL,show_spinner=False)
def load_data(repo,branch,token):
    headers={"Accept":"application/vnd.github+json"}
    if token: headers["Authorization"]="Bearer "+token
    s=requests.Session(); s.headers.update(headers)
    meta=s.get(f"https://api.github.com/repos/{repo}/commits/{branch}",timeout=20); meta.raise_for_status()
    commit=meta.json()["sha"]
    tables={}
    for f in CSV:
        r=s.get(f"https://raw.githubusercontent.com/{repo}/{branch}/{f}",timeout=20)
        if r.ok: tables[f]=pd.read_csv(StringIO(r.content.decode("utf-8-sig")),dtype=str,keep_default_na=False)
        else: tables[f]=pd.DataFrame()
    tree=s.get(f"https://api.github.com/repos/{repo}/git/trees/{commit}?recursive=1",timeout=20); tree.raise_for_status()
    profiles={}; theses={}
    for item in tree.json().get("tree",[]):
        p=item["path"]
        if p.startswith("companies/") and p.endswith("/company.yaml"):
            t=p.split("/")[1]; r=s.get(f"https://raw.githubusercontent.com/{repo}/{branch}/{p}",timeout=20)
            if r.ok: profiles[t]=yaml.safe_load(r.text) or {}
        if p.startswith("companies/") and p.endswith("/thesis.md"):
            t=p.split("/")[1]; r=s.get(f"https://raw.githubusercontent.com/{repo}/{branch}/{p}",timeout=20)
            if r.ok: theses[t]=r.text
    return tables,profiles,theses,commit
st.title("Next 10-Bagger Research")
st.caption("Local-first research intelligence · GitHub source of truth · Read-only")
with st.sidebar:
    page=st.radio("Research modules",["Executive Overview","Research Pipeline","Scoring Matrix","Company Deep Dive","Catalysts & Events","Research Monitoring"])
    st.caption(f"Repository: {REPO} · branch: {BRANCH}")
    if st.button("↻ Refresh data"): st.cache_data.clear(); st.rerun()
try:
    tables,profiles,theses,commit=load_data(REPO,BRANCH,os.getenv("GITHUB_TOKEN",""))
except Exception as e:
    st.error(f"GitHub data load failed: {e}"); st.info("Check repository visibility, network access, branch and optional token."); st.stop()
st.sidebar.success(f"Connected · {commit[:8]}")
st.sidebar.caption(f"Loaded {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}")
def df(name): return tables.get(name,pd.DataFrame()).copy()
def numeric(frame,col):
    if col not in frame: return pd.Series(dtype=float)
    return pd.to_numeric(frame[col].replace("",pd.NA),errors="coerce")
u=df("universe.csv")
if page=="Executive Overview":
    st.header(page); st.caption("Unknown and unverified values remain unavailable.")
    a,b,c,d=st.columns(4)
    a.metric("Universe",len(u)); b.metric("Sectors",u["Sector"].nunique() if "Sector" in u else 0)
    c.metric("Market caps populated",int(numeric(u,"Market Cap USD").notna().sum()))
    s=df("research_scores.csv"); d.metric("Tickers scored",s["Ticker"].nunique() if "Ticker" in s else 0)
    x,y=st.columns(2)
    with x:
        st.subheader("Companies by sector")
        if "Sector" in u: st.bar_chart(u["Sector"].replace("","Unclassified").value_counts())
    with y:
        st.subheader("Research status")
        if "Research Status" in u: st.bar_chart(u["Research Status"].replace("","Unclassified").value_counts())
    st.subheader("Dataset coverage")
    st.dataframe(pd.DataFrame({"Dataset":CSV,"Rows":[len(df(f)) for f in CSV]}),use_container_width=True,hide_index=True)
elif page=="Research Pipeline":
    st.header(page)
    if u.empty: st.warning("Universe unavailable.")
    else:
        a,b,c=st.columns(3)
        sec=a.selectbox("Sector",["All"]+sorted(u.get("Sector",pd.Series(dtype=str)).replace("","Unclassified").unique()))
        status=b.selectbox("Status",["All"]+sorted(u.get("Research Status",pd.Series(dtype=str)).replace("","Unclassified").unique()))
        q=c.text_input("Ticker / company")
        v=u.copy()
        if sec!="All": v=v[v["Sector"].replace("","Unclassified")==sec]
        if status!="All": v=v[v["Research Status"].replace("","Unclassified")==status]
        if q: v=v[v["Ticker"].str.contains(q,case=False,na=False)|v["Company"].str.contains(q,case=False,na=False)]
        cols=[x for x in ["Ticker","Company","Sector","Industry","Research Status","Priority","Market Cap USD","Market Cap As Of","Revenue Growth YoY %","Gross Margin %","FCF Margin %","Last Reviewed"] if x in v]
        st.caption(f"{len(v)} companies"); st.dataframe(v[cols],use_container_width=True,hide_index=True)
elif page=="Scoring Matrix":
    st.header(page); st.caption("100-point framework. Final scores require all nine evidence-backed category ratings.")
    s=df("research_scores.csv")
    if s.empty: st.info("No scores recorded yet. No score is inferred from missing evidence.")
    else:
        s["Rating (0-5)"]=pd.to_numeric(s["Rating (0-5)"],errors="coerce")
        s["Weight (points)"]=pd.to_numeric(s["Weight (points)"],errors="coerce")
        for t,g in s.groupby("Ticker"):
            coverage=g.loc[g["Rating (0-5)"].notna(),"Weight (points)"].sum()
            complete=coverage>=100 and g["Category"].nunique()>=9
            st.write(f"**{t}** · Evidence coverage {coverage:.0f}% · "+(f"Final score: {(g['Rating (0-5)']*g['Weight (points)']/5).sum():.1f}/100" if complete else "Final score: N/A (incomplete evidence)"))
        st.dataframe(pd.DataFrame([{"Category":k,"Weight":v} for k,v in WEIGHTS.items()]),use_container_width=True,hide_index=True)
        t=st.selectbox("Inspect ratings",sorted(s["Ticker"].unique()))
        st.bar_chart(s[s["Ticker"]==t].set_index("Category")[["Rating (0-5)"]])
elif page=="Company Deep Dive":
    st.header(page)
    f=df("financial_metrics.csv"); q=df("quarterly_review.csv")
    tickers=sorted(set(profiles)|set(theses)|(set(f["Ticker"]) if "Ticker" in f else set()))
    if not tickers: st.info("No company profiles or financial metrics available.")
    else:
        t=st.selectbox("Company",tickers); st.subheader(t)
        with st.expander("Company profile",expanded=True): st.json(profiles.get(t,{"status":"No company.yaml found"}))
        tab1,tab2,tab3=st.tabs(["Thesis","Financial metrics","Quarterly review"])
        with tab1: st.markdown(theses.get(t,"No thesis.md found."))
        with tab2:
            if not f.empty: st.dataframe(f[f["Ticker"]==t],use_container_width=True,hide_index=True)
            st.caption("GAAP/non-GAAP fields and share-count definitions are displayed as stored; do not conflate weighted-average diluted and period-end shares.")
        with tab3:
            if not q.empty: st.dataframe(q[q["Ticker"]==t],use_container_width=True,hide_index=True)
            else: st.info("No quarterly reviews.")
elif page=="Catalysts & Events":
    st.header(page); c=df("catalysts.csv"); ipo=df("ipo_tracker.csv")
    if c.empty: st.info("No catalyst records.")
    else:
        t=st.selectbox("Ticker",["All"]+sorted(c["Ticker"].unique()))
        st.dataframe(c if t=="All" else c[c["Ticker"]==t],use_container_width=True,hide_index=True)
    st.subheader("IPO, lock-up and supply events")
    if ipo.empty: st.info("No IPO tracking records.")
    else: st.dataframe(ipo,use_container_width=True,hide_index=True)
    st.caption("Unknown dates remain unknown; the dashboard does not infer event timing.")
else:
    st.header(page)
    for label,file in [("Priority Research","priority_research.csv"),("Watchlist","watchlist.csv"),("Rejected","rejected.csv")]:
        with st.expander(label,expanded=label=="Priority Research"):
            v=df(file)
            if v.empty: st.info("No records.")
            else: st.dataframe(v,use_container_width=True,hide_index=True)
    st.subheader("Source register")
    src=df("sources/source-register.csv")
    if not src.empty: st.dataframe(src,use_container_width=True,hide_index=True)
    st.subheader("Universe evidence fields")
    cols=[c for c in ["Ticker","Company","Market Cap USD","Market Cap As Of","Source URL","Last Reviewed"] if c in u]
    if cols: st.dataframe(u[cols],use_container_width=True,hide_index=True)
