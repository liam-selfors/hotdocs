# AC-GATE-026

Covers: R-GATE-019
Kind: generated-test

Stand-ins: `testing.md`. comp-foo's `component.md` has `depends_on:
[comp-bar]` and comp-bar's has `depends_on: [comp-baz]`.
check_provenance returns a short-circuiting hit. current_provenance_key
gives indirect_code {"baz": "sha256:new"} and testing_hash "sha256:t".
The committed manifest is `testing.md`'s, plus testing_hash "sha256:t"
and indirect_code {"baz": "sha256:old"}. verify records its arguments
and keyword arguments and returns the report a scenario names.
`specs/components/foo/testing.md` does not exist, so `R-GATE-020`
lets the hit short-circuit.

```gherkin
Given verify returns overall "pass"
When run_component_gates("comp-foo", repo_root, "m") is called
Then verify was called once with mutate=False and no judge or test
  author, run_attempts and make_closures were never called,
  write_provenance was called once with indirect_code
  {"baz": "sha256:new"}, reverified is true, miss_reason is "indirect
  dependency code differs", and stderr has the line "comp-foo: baz,
  reached through bar, changed its code since the record; running its
  committed tests"

Given verify returns overall "fail" with two criteria "fail"
  (failure_origin "implementation")
When run_component_gates("comp-foo", repo_root, "m") is called
Then stderr has the line "comp-foo: 2 tests fail after baz changed;
  regenerating" before run_attempts was called, run_attempts was
  called once, and notes holds that line's text

Given the same report
When run_component_gates("comp-foo", repo_root, None,
  reverify_only=True) is called
Then blocked is true, block_reason is "reverify_refused", miss_reason
  is "indirect dependency code differs: 2 tests fail", and
  write_provenance and run_attempts were never called

Given verify returns overall "fail" with one criterion "fail" whose
  failure_origin is "environment" and failure_detail.message "node not
  found"
When run_component_gates("comp-foo", repo_root, "m") is called
Then blocked is true, block_reason is "environment_failed",
  miss_reason is "indirect dependency code differs: tests fail in this
  environment (node not found)", and run_attempts was never called

Given the committed manifest's indirect_code equals the key's
When run_component_gates("comp-foo", repo_root, "m") is called
Then provenance_hit is true and verify was never called
```
