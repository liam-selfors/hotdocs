# AC-GATE-023

Covers: R-GATE-018
Kind: generated-test

A CLI test (`testing.md`): the repo_root holds
specs/components/foo/component.md, bar/component.md and baz/component.md
with ids comp-foo, comp-bar and comp-baz, and gen/bar/.provenance.json
holds the committed manifest (`testing.md`). Each miss has
code_changes []. verify returns overall
"pass" and the scans {"blocked": false} and {"flagged": false}.
assemble and run_attempts raise AssertionError("generation called").

```gherkin
Given check_provenance gives comp-foo a short-circuiting hit, comp-bar
  a miss with reason "hash formula differs" and comp-baz a miss with
  reason "spec_bundle_hash differs"
When main(["generate", "--reverify-only", "comp-bar", "comp-baz",
  "--model=m", "--repo-root=<repo_root>"]) runs
Then it returns 1, its stdout holds the lines "comp-bar: reverified",
  "comp-baz: reverify_refused", "miss: spec_bundle_hash differs" and
  "run hotdocs generate comp-baz to regenerate it", in that order, and
  neither assemble nor run_attempts was called

When main(["generate", "--reverify-only", "--all-stale", "--model=m",
  "--repo-root=<repo_root>"]) runs
Then it returns 1, no stdout line starts with "comp-foo:", and its last
  line is "reverify-only: 1 reverified, 1 blocked, 1 current"

When main(["generate", "--reverify-only", "comp-bar", "--model=m",
  "--repo-root=<repo_root>"]) runs
Then it returns 0

Given check_provenance gives comp-bar and comp-baz each a miss with
  reason "hash formula differs", and
  specs/components/baz/acceptance/AC-BAZ-001.md holds "# AC-BAZ-001", a
  blank line, "Covers: R-BAZ-001" and "Kind: llm-judge", so comp-baz
  can't be re-verified without a model (`R-GATE-021`)
When main(["generate", "--reverify-only", "comp-baz", "comp-bar",
  "--repo-root=<repo_root>"]) runs
Then it returns 1, its stdout holds the lines "comp-baz: model_needed",
  "note: comp-baz needs a model to re-verify AC-BAZ-001: pass --model=<provider>:<model>"
  (the angle brackets are literal) and
  "comp-bar: reverified", in that order, stderr is empty, and
  make_closures was never called

When main(["generate", "--reverify-only", "comp-bar",
  "--repo-root=<repo_root>"]) runs
Then it returns 0 and stderr is empty

When main is called with ["generate", "comp-bar"], ["generate",
  "comp-bar", "comp-baz",
  "--model=m"], ["generate", "--all-stale", "--model=m"],
  ["generate", "--reverify-only", "--model=m"], ["generate",
  "--reverify-only", "--all-stale", "comp-bar", "--model=m"] or
  ["generate", "--reverify-only", "comp-bar", "--max-attempts=2",
  "--model=m"], each with "--repo-root=<repo_root>"
Then each returns 2 and check_provenance was never called
```
