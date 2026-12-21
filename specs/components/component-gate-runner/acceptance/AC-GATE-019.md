# AC-GATE-019

Covers: R-GATE-009
Kind: generated-test

What drifted, shown to the person (`D445`), with the faked dependencies
of AC-GATE-009. F is "run(a) is documented, but gen/foo/foo.py defines
run(a, repo_root)".

```gherkin
Given a provenance miss with reason "no manifest" and a faked run_attempts whose last attempt is
  "verification_failed" and whose report has overall "fail", one
  criterion AC-FOO-001 with result "pass", interface_drift true,
  interface_drift_findings [F], mutation_score 1.0, mutation_threshold
  0.8 and mutation_error None, its generation_result {"files": {"foo.py":
  "x = 1\n"}, "model_call_error": None}
When main(["generate", "comp-foo", "--model=m",
  "--repo-root=<repo_root>"]) runs
Then it returns 1 and its stdout holds the line "interface drift: " + F
  exactly once

Given the same, but the report has interface_drift false and no
  interface_drift_findings field
When main runs the same way
Then no line of its stdout starts with "interface drift:"
```
