# AC-SCENARIO-023

Covers: R-SCENARIO-010
Kind: generated-test

P-X has one realizing component and the generated-test scenarios CS-X-001
and CS-X-002. The fake author_test appends its bundle's criterion_id to a
log outside repo_root and returns a file at that scenario's path in
verification/capabilities/P-X/generated-test/, whose content is the
current header line `R-SCENARIO-007` defines for that bundle, then a test
that passes, or for CS-X-002 on its first call only, one that fails.

```gherkin
Given run_capability_gates("P-X", repo_root, "m") has run once, so the
  record is a hit with CS-X-001 "pass" and CS-X-002 "fail"
When run_capability_gates("P-X", repo_root, "m2", rerun=True) is called
Then author_test was called again for CS-X-002 only, the result has hit
  false, reason "rerun requested" and overall "pass", and the record
  holds that report and model "m2"

Given that passing record
When run_capability_gates("P-X", repo_root, "m3", rerun=True) is called
Then author_test was not called again, and the record holds model "m3"

Given that record
When run_capability_gates("P-X", repo_root, rerun=True) is called with no
  model
Then ModelRequiredError is raised and the record is unchanged
```
