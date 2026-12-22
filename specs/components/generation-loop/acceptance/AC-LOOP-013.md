# AC-LOOP-013

Covers: R-LOOP-003
Kind: generated-test

Every report has mutation_error None, mutation_score 1.0 and
mutation_threshold 0.8. F1 is "run(a) is documented, but gen/widget/widget.py defines run(a, b)"
and F2 the same ending "defines run(a, c)".

```gherkin
Given a generate stand-in returning files {"widget.py": "X = 1"} and
  recording its feedback argument, a passing check_surface, and a verify
  stand-in returning, in call order, overall "fail" with
  interface_drift True, interface_drift_findings [F1] and criteria
  [{"id": "AC-W-1", "covers": "R-W-1", "result": "fail",
  "failure_origin": "implementation"}]; then overall "fail" with
  interface_drift True, interface_drift_findings [F2] and criteria
  [{"id": "AC-W-1", "covers": "R-W-1", "result": "pass"}]; then overall
  "pass" with interface_drift False and interface_drift_findings []
When run_attempts("comp-widget", bundle, repo_root, "m",
  retry_feedback=["R-W-9"]) is called
Then the feedback arguments generate received are ["R-W-9"],
  ["R-W-1", "R-W-9", "interface drift: " + F1] and
  ["R-W-1", "R-W-9", "interface drift: " + F2]; each attempt's
  retry_feedback equals the list its generate call received; the
  attempts' failed_requirements are ["R-W-1"], [] and []; and passed is
  True

Given the verify stand-in's first report instead has
  interface_drift_findings [F1, F2] and criteria [], and its second
  overall "pass"
When run_attempts is called with no retry_feedback
Then the feedback arguments are None and ["interface drift: " + F1,
  "interface drift: " + F2]
```
