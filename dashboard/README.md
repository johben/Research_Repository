# Next 10-Bagger Research Dashboard

Read-only local Streamlit application for `johben/Research_Repository`. GitHub remains the source of truth.

## Architecture

- `app.py`: application bootstrap and page routing.
- `config/`: environment settings and canonical scoring weights.
- `models/`: domain structures and repository snapshot.
- `services/`: GitHub access, repository loading, validation, pipeline, scoring, research-intelligence and technical-data quality logic.
- `components/`: reusable presentation components.
- `views/`: Streamlit research modules with one consistent sidebar.
- `tests/`: unit tests for scoring, pipeline, validation, matching, research intelligence and technical data.

## Research Intelligence

The Research Intelligence module adds:

- An evidence-aware research queue using explicit repository priority, then lower evidence coverage as a workflow ordering aid.
- Coverage across eight evidence domains: issuer profile, market data, financials, thesis, research score, catalysts, quarterly review and source register.
- Side-by-side comparison of 2–5 companies using recorded repository values only.
- A read-only decision log backed by `research_decisions.csv`.

Coverage is a completeness indicator, not an investment-quality score. Queue order is not a stock ranking, expected-return forecast or recommendation. Missing evidence remains missing and does not imply weak fundamentals. Final scores are shown only when the existing nine-category scoring service reports a complete score. The dashboard does not write back to GitHub.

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

Public repository access needs no token. For a private repository set `GITHUB_TOKEN` to a fine-grained token with read-only Contents permission.

Optional environment variables:

- `CACHE_TTL_SECONDS` (default 300).
- `GITHUB_TIMEOUT_SECONDS` (default 20).

## Data integrity

- Unknown values remain blank; missing data is never converted to zero.
- No scores or catalyst dates are inferred.
- A final score requires all nine categories, valid 0–5 ratings and canonical weights.
- GAAP/non-GAAP and weighted-average diluted vs period-end shares are not conflated.
- Scoring Matrix supports interactive local assessments and CSV draft export; it does not write to repository files.
- Universe validation distinguishes Eligible, Pending and Ineligible based on documented evidence.
- Matching Companies provides configurable Master, Fundamental and Technical views; technical indicators are never fabricated.
- Research Intelligence separates evidence completeness from investment quality and maintains a read-only decision history.
- Technical metrics are recorded observations only. Missing technical data remains blank and is never converted to zero.

## Technical Intelligence

Root-level `technical_metrics.csv` is a point-in-time observation ledger.

Each observation must include:

- Ticker.
- Price as-of date.
- Technical source URL.
- Technical source type.

Optional metrics include:

- Price.
- SMA 20, 50 and 200.
- EMA 8 and 21.
- RSI 14.
- ATR 14.
- Relative volume.
- Average dollar volume.
- 52-week high and low.

The Technical View validates provenance, dates, duplicate observations, ranges and freshness. Missing metrics remain N/A until source-backed observations are supplied.

The dashboard does not calculate indicators from price history, manufacture market data or generate buy/sell signals. Market data provider integration is outside the scope of this foundation.

## Tests

Run `pytest -q` from the dashboard directory.
