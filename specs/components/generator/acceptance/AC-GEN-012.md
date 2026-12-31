# AC-GEN-012

Covers: R-GEN-011
Kind: generated-test

```gherkin
Given a mock model that records each call and returns what llm-endpoint
  returns for a call past its time limit: text None and model_call_error
  {"category": "timeout", "message": "timed out"}
When generate is called
Then model_call_error is that dict, files is {}, cache_hit is false,
  nothing is written under gen/, and the mock model recorded exactly one
  call
```
