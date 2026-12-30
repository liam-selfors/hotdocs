# AC-LOOP-014

Covers: R-LOOP-004
Kind: generated-test

F1 is "run(a) is documented, but gen/widget/widget.py defines run(a, b)"
and F2 the same ending "defines run(a, c)". The generate stand-in returns
files {"widget.py": "X = 1"} and check_surface passes. Every report has
criteria [{"id": "AC-W-1", "covers": "R-W-1", "result": "pass"}],
mutation_error None and mutation_threshold 0.8; a failing one has
interface_drift True, and a passing one interface_drift False,
interface_drift_findings [] and mutation_score 1.0.

```gherkin
Given a verify stand-in always returning overall "fail",
  interface_drift_findings [F1] and mutation_score 1.0
When run_attempts("comp-widget", bundle, repo_root, "m",
  max_attempts=3) is called
Then generate was called twice and stop_reason is "repeated_failure"

Given the same, but the findings are [F1], [F2] and [F1] on its first,
  second and third calls
When run_attempts is called the same way
Then generate was called three times and stop_reason is "max_attempts"

Given a verify stand-in returning first overall "fail" with findings [F1]
  and mutation_score 0.5, then overall "pass"
When run_attempts is called the same way
Then generate was called twice and stop_reason is "passed": a score below
  its threshold does not end the loop while the interface drifts
```
