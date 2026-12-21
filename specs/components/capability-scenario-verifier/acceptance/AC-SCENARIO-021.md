# AC-SCENARIO-021

Covers: R-SCENARIO-009
Kind: generated-test

P-X has one realizing component comp-foo and the scenarios CS-X-001,
generated-test, and CS-X-002, llm-judge. The fake test-author and
llm-endpoint append a line to a log outside repo_root when loaded. The
test writes the committed test test_cs_x_001.py itself, its first line
"# hotdocs-criterion: sha256:0000" (not current), and the record, whose
report has CS-X-001 "pass" and CS-X-002 {"id": "CS-X-002", "kind":
"llm-judge", "result": "pass", "rationale": "ok"}.

```gherkin
Given the committed test's one function passes
When rerun_capability_scenarios("P-X", repo_root) is called
Then the report's only key is "P-X", overall is "pass", its scenarios are
  {"id": "CS-X-001", "kind": "generated-test", "result": "pass"} and
  {"id": "CS-X-002", "kind": "llm-judge", "result": "pass", "rationale":
  "ok", "recorded": true}, the log is empty, and every file under
  repo_root but __pycache__ is unchanged and none was added

Given the committed test's one function asserts False
When it is called
Then CS-X-001 is "fail" with a non-empty reason and overall is "fail"

Given the committed test is deleted
When it is called
Then CS-X-001 is "fail" with reason "no committed test", overall is
  "fail", and the log is empty

Given the record's CS-X-002 entry is removed
When it is called
Then CS-X-002 is "fail" with reason "no recorded verdict"

Given a capability_id no specs/product file declares
When it is called
Then UnknownCapabilityError is raised
```
