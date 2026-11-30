# AC-DOCS-002

Covers: R-DOCS-002
Kind: generated-test

```gherkin
Given a component node whose documents, verification (with criteria
  and requirement_results), provenance, size_status, sealed,
  pinned_overrides and owners each hold a distinctive value, its
  verification shaped as a VerificationReport: requirement_results maps
  each R-id to "pass" or "fail", and each criteria entry is
  {"id": <AC-id>, "covers": <R-id>, "kind": <kind>, "result": "pass" |
  "fail" | "skipped"}
When render_docs_site runs
Then that component's detail view includes every one of those values
```
