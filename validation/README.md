# Universe validation

The validation engine separates issuer identity/listing evidence from market observations and evaluates provenance at the field-group level.

## Inputs
- `issuer_profiles.csv`: legal identity, exchange, country of incorporation, listing status, security type, `Last Verified`, `Source URL` and `Source Type`.
- `market_data.csv`: market capitalization, as-of date, ADV, price, shares and float, with `Market Data Source URL` and `Market Data Source Type`.
- `universe.csv`: discovery cohort and sector classification.

## Evidence rules
- Issuer evidence requires a source URL, source type and last-verified date.
- Issuer evidence older than 365 days is stale by default.
- Market evidence requires its own source URL and source type; an issuer-profile URL cannot substitute for a market-data source.
- Market-cap observations older than 90 days are stale by default.
- Future-dated observations are invalid for validation and remain Pending.
- Duplicate ticker rows in either evidence ledger are flagged for review. The last row is used for display only; duplicates do not silently become trusted evidence.
- The UI exposes field-group checks and an evidence register with source provenance.

## Eligibility logic
- Market-cap target: USD 100 million to USD 2 billion inclusive.
- Supported US listing venues: NASDAQ, NYSE and NYSE American.
- Listing status must be Active, Listed or Trading.
- Missing, incomplete, duplicated or stale evidence remains Pending unless a known criterion independently fails.
- A known unsupported exchange, inactive listing, out-of-range market cap, or configured liquidity-threshold failure is Ineligible.
- Country of incorporation is informational, not a hard exclusion: US-listed foreign issuers may qualify.
- ADV is informational unless a minimum liquidity threshold is explicitly configured.

No issuer or market data is automatically populated or inferred. Add only source-backed observations and preserve their as-of dates. Eligibility is a rules-based screening result, not an investment recommendation.
