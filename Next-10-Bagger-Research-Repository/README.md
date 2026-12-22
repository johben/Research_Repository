# Next 10-Bagger Research Repository

Hybrid, local-first research system: spreadsheet for structured tracking + Markdown/Git for durable research notes.

## Mandate
- US-listed equities; target market cap USD 100M–2B (re-verify at every review).
- IPO scope: both recent IPOs and established companies.
- Focus: Semiconductors & AI; Cybersecurity & Software; Healthcare & MedTech; Industrial & Robotics; Fintech.
- Profitability flexible; assess growth quality, unit economics, cash runway and dilution.
- Goal: find asymmetric opportunities; no company is presumed capable of a 10x return.

## Workflow
1. Add names to MASTER_UNIVERSE with observation date and source.
2. Verify listing, market cap, sector, liquidity, share structure and eligibility.
3. Rate evidence-backed criteria in SCORING_MODEL (0–5). Blank = unknown, not zero.
4. Promote candidates to PRIORITY_RESEARCH and create `companies/TICKER/thesis.md`.
5. Capture financials, catalysts, risks and source URLs.
6. Review after every earnings report and at least quarterly.
7. Log rejected names and explicit revisit triggers.

## Files
- `Next-10-Bagger-Tracker.xlsx`: master workbook; upload to Google Drive and open in Google Sheets.
- `companies/`: one thesis folder per company.
- `sectors/`, `ipo-tracking/`, `quarterly-reviews/`, `rejected-companies/`, `sources/`: research records.
- CSV files: portable exports / Git-friendly data layer.

## Scoring
The 100-point score prioritizes diligence; it is not a probability of success or a price target. Do not score missing data as zero. A high score never overrides fraud, governance, liquidity, solvency or valuation concerns.

## Google Sheets
Upload the XLSX to Drive → Open with Google Sheets. Verify formulas and dropdowns after conversion.

## Git on macOS
```bash
cd /path/to/Next-10-Bagger-Research-Repository
git init && git add . && git commit -m "Initialize research repository"
```

## Evidence standards
For every material fact record source URL, publication date and data-as-of date. Distinguish GAAP/non-GAAP. Track SBC, diluted shares, warrants, convertibles, ATM programs and follow-on offerings. Market cap, float, ownership and valuation are time-sensitive.

**Important:** do not assume institutional investors face a universal 10% ownership cap. Constraints vary by regulation, mandate, liquidity, control implications and issuer-specific terms.
