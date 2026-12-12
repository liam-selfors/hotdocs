# AC-LOOP-011

Covers: R-LOOP-004
Kind: generated-test

```gherkin
Given a generate stand-in returning files {"widget.py": "X = 1"}, a
  passing check_surface, and a verify stand-in always returning overall
  "fail", criteria [{"covers": "R-W-1", "result": "pass"}],
  mutation_error None, mutation_score 0.6 and mutation_threshold 0.8
When run_attempts("comp-widget", bundle, repo_root, "m",
  max_attempts=3) is called in single mode
Then generate and verify were each called once, the only attempt's
  outcome is "verification_failed" with failed_requirements [], passed
  is False, stop_reason is "mutation", and commit_cache was never
  called

Given the same, but the verify stand-in's criteria are [{"covers":
  "R-W-1", "result": "fail", "failure_origin": "implementation"}]
When run_attempts is called the same way
Then generate was called three times and stop_reason is "max_attempts"

Given the same as the first, but mutation_score None and
  mutation_error "mutation baseline failed in the sandbox"
When run_attempts is called the same way
Then generate was called three times and stop_reason is "max_attempts"
```
