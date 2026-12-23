# AC-GATE-025

Covers: R-GATE-011
Kind: generated-test

```gherkin
Given check_provenance returns hit false, reason "depends_on changed",
  code_changes [] and notes [], and run_attempts returns a passing loop
When run_component_gates("comp-foo", repo_root, "m") is called
Then verify was never called before run_attempts, run_attempts was
  called once, and miss_reason is "depends_on changed"

Given instead reason "spec_bundle_hash differs" and notes
  ["couldn't compare depends_on: manifest not committed"], and verify
  returning overall "fail"
When main(["generate", "comp-foo", "--model=m",
  "--repo-root=<repo_root>"]) runs (a CLI test, `testing.md`)
Then its stdout has the line
  "note: couldn't compare depends_on: manifest not committed"
```
