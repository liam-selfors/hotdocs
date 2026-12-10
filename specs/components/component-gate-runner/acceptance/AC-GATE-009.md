# AC-GATE-009

Covers: R-GATE-009
Kind: generated-test

```gherkin
Given the faked dependencies, a provenance miss, and a faked
  run_attempts returning passed true with one attempt entry
  {"number": 1, "outcome": "passed"}
When main(["generate", "comp-foo", "--model=m", "--seed=2",
  "--retry-feedback=R-FOO-001,R-FOO-002", "--repo-root=<repo_root>",
  "--format=json"]) runs
Then it returns 0, prints JSON whose blocked is false, and run_attempts
  received model "m", seed 2 and ["R-FOO-001", "R-FOO-002"]

Given the same
When main(["generate", "comp-foo", "--model", "m", "--repo-root",
  "<repo_root>", "--format", "text"]) runs
Then it returns 0 and prints text containing "comp-foo", "passed" and
  "attempt 1: passed"

Given a faked run_attempts whose last attempt is "generation_failed"
  with model_call_error {"category": "empty_response", "message": "no
  files"}
When main runs generate for comp-foo with --model=m
Then it returns 1 and prints text containing
  "model_call_error: empty_response: no files"

Given a faked run_attempts whose last attempt is "surface_failed", with
  one file, verification_report None and a surface_report whose one
  finding has message "static/a.js: no interface file"
When main runs generate for comp-foo with --model=m
Then it returns 1 and prints text containing "surface_check_failed" and
  "surface: static/a.js: no interface file"

Given verify returning overall "fail" with one criterion AC-FOO-001,
  result "fail", failure_origin "test", failure_detail message
  "test authoring failed: network: dropped"
When main runs generate for comp-foo with --model=m
Then it returns 1 and prints text containing "test_authoring_failed"
  and "AC-FOO-001: test authoring failed: network: dropped"

Given verify returning overall "fail" with one criterion whose
  failure_detail actual is {"b", "a"}
When main runs generate for comp-foo with --model=m --format=json
Then it returns 1 and prints JSON in which that actual is ["a", "b"]

Given verify returning overall "fail", mutation_score None and
  mutation_error "mutation baseline failed in the sandbox: pytest exited 1"
When main runs generate for comp-foo with --model=m
Then it returns 1 and prints text containing
  "mutation_error: mutation baseline failed in the sandbox: pytest exited 1"

Given run_attempts whose last attempt is "verification_failed" and
  whose verification report has overall "fail", one criterion
  AC-FOO-001 with result "pass", mutation_score 0.6052631578947368,
  mutation_killed 23, mutation_mutants 38, mutation_threshold 0.8,
  mutation_survivors ["foo.py:12: a < b -> a >= b"] and mutation_error
  None
When main runs generate for comp-foo with --model=m
Then it returns 1 and prints text containing "verification_failed",
  "mutation: 0.605 (23/38) < 0.80" and
  "  survived: foo.py:12: a < b -> a >= b"

Given run_attempts whose last attempt is "verification_failed" and
  whose report has one criterion AC-FOO-002 with result "fail",
  failure_origin "implementation" and failure_detail message
  "expected 3, got 4"
When main runs generate for comp-foo with --model=m
Then it returns 1 and prints text containing
  "AC-FOO-002: expected 3, got 4"

Given a faked license scan with evaluated false and reason
  "no-reference-corpus"
When main runs generate for comp-foo with --model=m
Then it prints text containing
  "license_scan not evaluated: no-reference-corpus"

Given a faked current_provenance_key that raises a PreconditionFailure
  whose message is "corpus is not lint-clean: specs/components/foo/component.md:3: R-LINT-024: cites D1"
When main runs generate for comp-foo with --model=m
Then it returns 1, stderr is exactly one line, "generate: comp-foo:
  corpus is not lint-clean: specs/components/foo/component.md:3:
  R-LINT-024: cites D1", and run_attempts was never called

Given no --model, or the component id "comp-nope" with no spec
  directory, or --seed=x, or --format=bogus, or an unknown argument,
  or ["build", "comp-foo", "--model=m"], or "--model" as the last
  argument with no value
When main runs
Then it returns 2, its first stderr line starts "usage error: ", and no
  faked dependency was called
```
