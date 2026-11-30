# AC-SCENARIO-017

Covers: R-SCENARIO-001
Kind: generated-test

```gherkin
Given one generated-test scenario whose injected test_author returns
  model_call_error {"category": "auth", "message": "401 from backend"}
  and no file
When run_capability_scenarios runs
Then the scenario is "fail" with reason "auth: 401 from backend"

Given one compiled scenario whose Gherkin the compiler rejects
When run_capability_scenarios runs
Then the scenario is "fail" and its reason is the compile error's
  message, non-empty

Given one generated-test scenario whose test passes
When run_capability_scenarios runs
Then the entry is exactly {"id", "kind", "result": "pass"} with no reason
```
