# AC-SCENARIO-018

Covers: R-SCENARIO-004
Kind: generated-test

```gherkin
Given a capability whose committed record has the current gate_version
  and content_hash and a failing report whose only scenario entry is
  {"id": "CS-X-001", "kind": "generated-test", "result": "fail",
  "reason": "auth: 401 from backend", "environment": true}
When check_capability_provenance runs
Then hit is false, reason is "environment failure recorded" and the
  report is null

Given the same record whose entry has no "environment" key
When check_capability_provenance runs
Then hit is true, reason is null and the report is the recorded one

Given the same record but gate_version "capability_scenario_verifier@4.0.0"
When check_capability_provenance runs
Then hit is false and reason is "gate version differs"
```
