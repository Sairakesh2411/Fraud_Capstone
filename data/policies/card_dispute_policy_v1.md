# FinTrust Card Dispute and Fraud Review Policy
Document: FinTrust Card Dispute and Fraud Review Policy
Version: 1.0

## Section 1 — Scope and Human Control
This synthetic training policy governs investigation routing for card-payment and digital-transfer disputes. The investigation system may organize evidence, retrieve policy passages, and recommend a review route. It must not decide whether fraud occurred, issue refunds, freeze accounts, or close consequential cases without an authorized fraud analyst.

## Section 2 — Unauthorized Transaction Indicators
Unauthorized-payment review should consider customer statements, transaction location compared with the customer-reported location, device recognition, authentication evidence, merchant history, beneficiary characteristics, transaction amount, and prior confirmed customer instructions. A mismatch between customer-reported and transaction-associated location is an indicator, not proof of fraud.

## Section 3 — Evidence Sufficiency and Abstention
If authentication evidence, device telemetry, merchant evidence, or customer confirmation is unavailable or pending, the system must identify the missing evidence and avoid definitive conclusions. Cases with material missing evidence should be routed to enhanced due diligence or held for evidence collection according to urgency.

## Section 4 — Duplicate Payment Review
Duplicate-payment allegations should compare amount, currency, merchant or beneficiary, timestamps, authorization references, and settlement status. Analysts should verify whether two or more independent customer authorizations exist before any adjustment.

## Section 5 — Review Routing and Priority
High priority is appropriate when multiple strong indicators coexist, such as an unrecognized device, location contradiction, pending or failed authentication evidence, and a material transaction amount. Urgent priority is appropriate when failed authentication evidence or repeated high-risk indicators affect a large transaction. Standard review is appropriate for isolated weak indicators with complete evidence. All recommendations require human review.

## Section 6 — Analyst Disposition and Audit
The authorized analyst must record identity, approval or rejection of the recommended route, final routing, rationale, and timestamp. Every evidence lookup, generated recommendation, retrieval result, and disposition must be written to an immutable append-only audit trail with traceable event identifiers.
