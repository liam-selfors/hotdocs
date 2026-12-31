# AC-LOOP-012

Covers: R-LOOP-004
Kind: generated-test

```gherkin
Given a repo_root with no verification/widget/ directory, so there is no
  test file to delete, a generate stand-in returning files
  {"widget.py": "X = 1"}, a
  passing check_surface, and a verify stand-in always returning overall
  "fail", criteria [{"id": "AC-W-1", "covers": "R-W-1", "result":
  "fail", "failure_origin": "implementation", "failure_detail":
  {"message": "kind differs", "expected": "value_conflict", "actual":
  "attribute"}}], mutation_error None, mutation_score 1.0 and
  mutation_threshold 0.8
When run_attempts("comp-widget", bundle, repo_root, "m",
  max_attempts=3) is called in single mode
Then generate and verify were each called twice, both attempts'
  outcome is "verification_failed", passed is False and stop_reason is
  "repeated_failure"

Given the same, but the verify stand-in's failure_detail "actual" is
  "a1", "a2" and "a3" on its first, second and third calls
When run_attempts is called the same way
Then generate was called three times and stop_reason is "max_attempts"

Given the same as the first, but the criterion has no failure_detail
When run_attempts is called the same way
Then generate was called three times and stop_reason is "max_attempts"

Given the same as the first, but a check_surface stand-in failing on
  the second call only
When run_attempts is called the same way
Then generate was called three times, the attempts' outcomes are
  "verification_failed", "surface_failed" and "verification_failed",
  and stop_reason is "max_attempts"
```
