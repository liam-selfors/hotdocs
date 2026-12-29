# AC-TRACK-007

Covers: R-TRACK-007
Kind: generated-test

```gherkin
Given a GenerationResult with files {} and model_call_error
  {"category": "network", "message": "down"}, and no
  VerificationReport (generation itself failed, nothing to verify)
When write_attempt_record runs for that component
Then one AttemptRecord is written to
  .hotdocs/attempts/<component_id>/ with generation populated,
  verification null, and duckdb's read_json over
  .hotdocs/attempts/<component_id>/*.json returns one row whose
  component_id is that component's id, whose verification is null and
  whose generation is not
```
