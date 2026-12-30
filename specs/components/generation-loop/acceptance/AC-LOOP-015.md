# AC-LOOP-015

Covers: R-LOOP-004
Kind: generated-test

```gherkin
Given a repo_root whose verification/widget/generated-test/test_ac_w_1.py
  holds "x = 1", a generate stand-in returning files
  {"widget.py": "X = 1"}, a passing check_surface, and a verify stand-in
  that writes "x = 1" to that file when it is missing and always returns
  overall "fail" with criteria [{"id": "AC-W-1", "kind":
  "generated-test", "covers": "R-W-1", "result": "fail",
  "failure_origin": "implementation", "failure_detail": {"message":
  "kind differs", "expected": "a", "actual": "b"}}], interface_drift
  False, interface_drift_findings [], mutation_error None,
  mutation_score 1.0 and mutation_threshold 0.8
When run_attempts("comp-widget", bundle, repo_root, "m",
  max_attempts=5) is called in single mode
Then generate was called three times, the attempts' reauthored_tests are
  [], ["AC-W-1"] and [] in order, and stop_reason is "repeated_failure":
  the second attempt repeats the first, so the loop deletes the unchanged
  test file, which it does at most once per run, and tries again; the
  third repeats it with nothing left to delete

Given the same fixture with max_attempts=2
When run_attempts is called the same way
Then generate was called twice, both attempts' reauthored_tests are [],
  the test file still exists and stop_reason is "repeated_failure": no
  attempt is left, so nothing is deleted, and a last attempt that is a
  repeat stops for that and not for max_attempts

Given the first fixture, but the verify stand-in's third call returns
  overall "pass" with that one criterion's result "pass"
When run_attempts is called with max_attempts=5
Then generate was called three times and stop_reason is "passed"
```
