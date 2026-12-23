# Next 10-Bagger Research Dashboard

Read-only, local Streamlit interface for `johben/Research_Repository`. GitHub remains the source of truth.

## macOS quick start
```bash
cd dashboard
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export GITHUB_REPOSITORY=johben/Research_Repository
export GITHUB_BRANCH=main
streamlit run app.py
```
Public repository access needs no token. For a private repository set `GITHUB_TOKEN` to a fine-grained token with read-only Contents permission. Optional settings: `CACHE_TTL_SECONDS` (default 300).

## Modules
Executive Overview · Research Pipeline · Scoring Matrix · Company Deep Dive · Catalysts & Events · Research Monitoring.

## Integrity rules
Unknowns stay blank; missing data is never converted to zero. No scores or catalyst dates are inferred. Partial scoring is not presented as a final score. GAAP/non-GAAP and weighted-average diluted vs period-end shares are not conflated. Dashboard never writes to repository files.

## Tests
`pip install pytest` then `pytest -q`.
