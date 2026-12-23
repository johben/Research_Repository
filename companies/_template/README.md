# Company research profile template

Copy this folder to `companies/TICKER/` and replace placeholders with sourced facts. Do not leave placeholder values that could be mistaken for company data.

Recommended files:
- `company.yaml`: issuer identity, listing, business summary, research status and data-quality notes.
- `thesis.md`: executive summary, bull/base/bear cases, moat, risks, thesis breakers and decision log.
- `financials.csv`: period-based financial metrics with units, accounting basis, source URL, filing date and data-as-of date.
- `valuation.yaml`: valuation inputs and scenarios, each with an as-of date and source.
- `catalysts.csv`: event, date/window, type, impact hypothesis, probability status, monitor and source.
- `risks.md`: risk register and explicit thesis invalidation criteria.
- `sources.csv`: claim/metric, source name/type, publication date, data-as-of date, URL and notes.

Unknown values must remain blank or null, never zero. Distinguish reported facts from analyst hypotheses. Do not publish a final research score without complete evidence coverage.
