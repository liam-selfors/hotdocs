# AC-SCENARIO-016

Covers: R-SCENARIO-005
Kind: generated-test

```gherkin
Given one generated-test scenario whose injected test_author returns a
  test whose only function calls pytest.skip("no browser")
When run_capability_scenarios runs
Then the scenario is "fail", the capability's overall is "fail", and
  the entry's reason contains "skipped"

Given the test file holds no test function
When run_capability_scenarios runs
Then the scenario is "fail"

Given the test holds one passing and one skipped test function
When run_capability_scenarios runs
Then the scenario is "pass" and the entry has no reason
```
