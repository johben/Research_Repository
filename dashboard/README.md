# Next 10-Bagger Research Dashboard

Read-only local Streamlit application for `johben/Research_Repository`. GitHub remains the source of truth.

## Architecture
- `app.py`: application bootstrap and page routing.
- `config/`: environment settings and canonical scoring weights.
- `models/`: domain structures and repository snapshot.
- `services/`: GitHub access, repository loading, validation, pipeline, scoring and technical-data quality logic.
- `components/`: reusable presentation components.
- `views/`: research modules. Using `views/` avoids Streamlit's automatic `pages/` navigation.
- `tests/`: unit tests for scoring, pipeline, validation, matching and technical data.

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
- No scores, catalyst dates, market prices or technical indicators are inferred.
- Final research score requires all nine categories, valid 0–5 ratings and canonical weights.
- Technical metrics are recorded observations only. The dashboard validates provenance, dates, duplicates, ranges and freshness; it does not calculate indicators from price history.
- GAAP/non-GAAP and weighted-average diluted vs period-end shares are not conflated.
- Scoring Matrix supports interactive local assessments and CSV draft export; it does not write to repository files.
- Matching Companies provides configurable Master View, filing-backed Fundamental View and a source-backed Technical View.
- Schema issues are surfaced rather than silently repaired.

## Technical ledger
Root-level `technical_metrics.csv` is a point-in-time observation ledger. Each row must include ticker, price as-of date, source URL and source type. Optional indicators may remain blank until supplied by a documented provider or a reproducible, reviewed calculation pipeline. The Technical View labels stale and incomplete observations and never manufactures buy/sell signals.

## Tests
Run `pytest -q` from this directory.
