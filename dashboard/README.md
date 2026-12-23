# Next 10-Bagger Research Dashboard

Read-only local Streamlit application for `johben/Research_Repository`. GitHub remains the source of truth.

## Architecture
- `app.py`: application bootstrap and page routing.
- `config/`: environment settings and canonical scoring weights.
- `models/`: domain structures and repository snapshot.
- `services/`: GitHub access, repository loading, validation, pipeline and scoring logic.
- `components/`: reusable presentation components.
- `views/`: six research modules. Using `views/` avoids Streamlit's automatic `pages/` navigation, so the app has one consistent sidebar.
- `tests/`: unit tests for scoring, pipeline filtering, data validation and matching-view services.

## macOS setup (Fish shell)
```fish
cd dashboard
python3 -m venv .venv
source .venv/bin/activate.fish
python -m pip install --upgrade pip
pip install -r requirements.txt
set -x GITHUB_REPOSITORY johben/Research_Repository
set -x GITHUB_BRANCH main
streamlit run app.py
```
Public repository access needs no token. For a private repository set `GITHUB_TOKEN` to a fine-grained token with read-only Contents permission. Optional: `CACHE_TTL_SECONDS` (default 300), `GITHUB_TIMEOUT_SECONDS` (default 20).

## Data integrity
- Unknown values remain blank; missing data is never converted to zero.
- No scores or catalyst dates are inferred.
- A final score requires all nine categories, valid 0–5 ratings and canonical weights.
- GAAP/non-GAAP and weighted-average diluted vs period-end shares are not conflated.
- Scoring Matrix supports interactive local assessments and CSV draft export; it does not write to repository files.
- Pipeline filters and exports the filtered universe; Company Deep Dive presents available profile, thesis, financial and quarterly data; Catalysts & Events filters and sorts recorded events; Research Monitoring surfaces source coverage and review freshness.
- Matching Companies provides configurable Master View, filing-backed Fundamental View, and a Technical View that remains explicitly unavailable until source-backed technical metrics are added to `technical_metrics.csv`.
- Fundamental history is filtered to the current matching result set; missing financial observations remain N/A. Technical indicators and prices are never fabricated.
- Schema issues are surfaced rather than silently repaired.

## Tests
Run `pytest -q` from this directory.
