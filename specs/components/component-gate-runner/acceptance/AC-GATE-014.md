# AC-GATE-014

Covers: R-GATE-013
Kind: generated-test

```gherkin
Given a provenance miss with reason "no manifest", <repo_root>/gen/foo/foo.py holding "old = 1"
  and <repo_root>/verification/foo/generated-test/test_ac_foo_001.py
  holding "# old test" (specs/components/foo/acceptance/AC-FOO-001.md
  holding the line "Kind: generated-test", so it is kept), and a faked run_attempts that overwrites
  gen/foo/foo.py with "new = 2", writes
  verification/foo/generated-test/test_ac_foo_002.py holding
  "# new test", and returns passed false with one attempt whose outcome
  is "verification_failed", a generation result with one file and a
  verification report with overall "fail"
When run_component_gates is called
Then blocked is true; gen/foo/foo.py holds "old = 1";
  verification/foo/generated-test/ holds exactly test_ac_foo_001.py;
  <repo_root>/.hotdocs/failed/comp-foo/gen/foo.py holds "new = 2" and
  <repo_root>/.hotdocs/failed/comp-foo/verification/generated-test/test_ac_foo_002.py
  holds "# new test"

Given the same, but no gen/foo/ or verification/foo/ existed before
  the call
When run_component_gates is called
Then neither gen/foo/ nor verification/foo/ exists afterwards, and
  .hotdocs/failed/comp-foo/gen/foo.py holds "new = 2"

Given the same, but run_attempts returns passed true
When run_component_gates is called
Then gen/foo/foo.py holds "new = 2" and .hotdocs/failed/comp-foo/
  does not exist
```
