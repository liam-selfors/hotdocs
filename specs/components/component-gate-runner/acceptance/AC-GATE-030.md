# AC-GATE-030

Covers: R-GATE-021
Kind: generated-test

A CLI test (`testing.md`): the repo_root holds
specs/components/bar/component.md and baz/component.md with ids comp-bar
and comp-baz, and gen/bar/, a folder no stand-in creates, so the test
makes it, holds .provenance.json, the committed manifest (`testing.md`). specs/components/baz/acceptance/AC-BAZ-001.md holds
"# AC-BAZ-001", a blank line, "Covers: R-BAZ-001" and "Kind: llm-judge".
check_provenance gives each component a miss with reason "hash formula
differs", code_changes [] and notes []. verify returns overall "pass"
and the scans {"blocked": false} and {"flagged": false}.

```gherkin
Given that repo_root
When main(["generate", "--reverify-only", "comp-baz", "comp-bar",
  "--repo-root=<repo_root>"]) runs
Then it returns 1, its stdout holds the lines "comp-baz: model_needed",
  "note: comp-baz needs a model to re-verify AC-BAZ-001: pass --model=<provider>:<model>"
  (the angle brackets are literal) and "comp-bar: reverified", in that
  order, stderr is empty, and make_closures was never called

When main(["generate", "--reverify-only", "--all-stale",
  "--repo-root=<repo_root>"]) runs
Then it returns 1 and its last stdout line is
  "reverify-only: 1 reverified, 1 blocked, 0 current"

When main(["generate", "--reverify-only", "comp-bar",
  "--repo-root=<repo_root>"]) runs
Then it returns 0
```
