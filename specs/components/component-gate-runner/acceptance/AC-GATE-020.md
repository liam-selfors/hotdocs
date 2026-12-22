# AC-GATE-020

Covers: R-GATE-015
Kind: generated-test

T is "verification/foo/generated-test/". The repo_root holds
specs/components/foo/acceptance/AC-FOO-001.md with the line
"Kind: generated-test" and AC-FOO-003.md with "Kind: compiled", and T
holds test_ac_foo_001.py, test_ac_foo_002.py, test_ac_foo_003.py and
helper.py, each "x = 1".

```gherkin
Given the faked dependencies, a provenance miss with reason "no
  manifest", and a faked run_attempts that records whether
  T + "test_ac_foo_002.py" exists and returns passed true with one
  attempt entry {"number": 1, "outcome": "passed"}
When run_component_gates("comp-foo", repo_root, "m") is called
Then removed_tests is [T + "test_ac_foo_002.py", T + "test_ac_foo_003.py"],
  those two files are gone when run_attempts runs, and
  test_ac_foo_001.py and helper.py are still there

Given a short-circuiting hit instead
When run_component_gates("comp-foo", repo_root, "m") is called
Then removed_tests lists the same two paths and those files are gone

Given current_sealed_key returns a key for comp-foo and verify returns
  overall "pass"
When run_component_gates("comp-foo", repo_root, "m") is called
Then removed_tests is [] and all four files are still there

Given the provenance miss and run_attempts of the first scenario
When main(["generate", "comp-foo", "--model=m",
  "--repo-root=<repo_root>"]) runs
Then it returns 0 and its stdout holds the lines
  "removed " + T + "test_ac_foo_002.py" and
  "removed " + T + "test_ac_foo_003.py"
```
