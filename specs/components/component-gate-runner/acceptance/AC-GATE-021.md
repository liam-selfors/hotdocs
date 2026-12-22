# AC-GATE-021

Covers: R-GATE-016
Kind: generated-test

The committed manifest: `testing.md`. T is
"verification/foo/generated-test/". The repo_root holds
specs/components/foo/acceptance/AC-FOO-001.md and AC-FOO-002.md, each
with the line "Kind: generated-test", and T holds test_ac_foo_001.py
and test_ac_foo_002.py, each "x = 1". verify returns overall "pass",
the scans return {"blocked": false} and {"flagged": false}, and
run_attempts returns passed true with one attempt entry
{"number": 1, "outcome": "passed"}.

```gherkin
Given check_provenance returns hit false, reason "tests differ" and
  code_changes [T + "test_ac_foo_002.py"]
When run_component_gates("comp-foo", repo_root, "m") is called
Then test_ac_foo_002.py is gone when verify runs, test_ac_foo_001.py is
  still there, removed_tests is [T + "test_ac_foo_002.py"], reverified
  is true and run_attempts was never called

Given check_provenance returns reason "records differ" and
  code_changes []
When run_component_gates is called
Then reverified is true, removed_tests is [] and run_attempts was never
  called

Given check_provenance returns reason "spec_bundle_hash differs" and
  code_changes ["gen/foo/foo.py", T + "test_ac_foo_001.py"]
When run_component_gates is called
Then verify was never called, run_attempts was called once,
  test_ac_foo_001.py is gone when it runs, removed_tests is
  [T + "test_ac_foo_001.py"] and reverified is false
```
