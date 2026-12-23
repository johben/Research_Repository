# Universe validation

The validation engine separates issuer facts from market observations.

## Inputs
- `issuer_profiles.csv`: legal identity, exchange, incorporation country, listing status, security type, verification date and source.
- `market_data.csv`: market capitalization, as-of date, average daily dollar volume (ADV), price, shares and float, each with source metadata.
- `universe.csv`: discovery cohort and sector classification.

## Eligibility logic
- Market-cap target: USD 100 million to USD 2 billion inclusive.
- Supported US listing venues: NASDAQ, NYSE and NYSE American.
- Listing status must be Active, Listed or Trading.
- Missing issuer facts, market cap, dates or evidence remain Pending.
- A known exchange outside the supported set, inactive listing, or market cap outside the target is Ineligible.
- ADV is reported but is not a pass/fail criterion until a minimum liquidity threshold is explicitly approved. The engine accepts an optional threshold for future use.
- Country of incorporation is informational, not a hard exclusion: US-listed foreign issuers may qualify.

No data is automatically populated or inferred. Add only source-backed observations and preserve their as-of dates.
