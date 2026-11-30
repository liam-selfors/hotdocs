# AC-SCENARIO-019

Covers: R-SCENARIO-001
Kind: generated-test

```gherkin
Given one generated-test scenario whose injected test_author returns
  model_call_error {"category": "auth", "message": "401 from backend"}
  and no file
When run_capability_gates runs with a model
Then the scenario entry is "fail" with "environment": true, the
  record is written with that report, and a following
  check_capability_provenance returns hit false

Given one generated-test scenario whose test fails an assertion
When run_capability_gates runs with a model
Then the entry is "fail" with no "environment" key, and a following
  check_capability_provenance returns hit true
```
