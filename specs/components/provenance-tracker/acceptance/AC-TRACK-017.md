# AC-TRACK-017

Covers: R-TRACK-017
Kind: generated-test

Any faked provenance-checker provides current_sealed_key (returning None),
current_provenance_key, check_provenance and check_sealed_provenance
(`interface/library.md`); the corpus has the one component comp-foo.

```gherkin
Given check_provenance returning hit false, reason "environment differs"
  and environment_changes ["python: pygments 2.19.2 -> 2.20.0",
  "python: python 3.14.6 -> 3.14"]
When check_readiness(repo_root) is called
Then ready is false and not_ready_reasons is exactly
  ["comp-foo: environment differs (python: pygments 2.19.2 -> 2.20.0; python: python 3.14.6 -> 3.14) — hotdocs generate comp-foo re-verifies the committed code"]

Given environment_changes ["python: a1 added (1)", "python: a2 added (1)",
  "python: a3 added (1)", "python: a4 added (1)", "python: a5 added (1)",
  "python: a6 added (1)", "python: a7 added (1)"]
When check_readiness(repo_root) is called
Then the entry is exactly
  "comp-foo: environment differs (python: a1 added (1); python: a2 added (1); python: a3 added (1); python: a4 added (1); python: a5 added (1); and 2 more) — hotdocs generate comp-foo re-verifies the committed code"

Given reason "environment differs" and no environment_changes field
When check_readiness(repo_root) is called
Then the entry is exactly
  "comp-foo: environment differs (no details) — hotdocs generate comp-foo re-verifies the committed code"

Given check_provenance returning hit false, reason "spec_bundle_hash differs"
  and environment_changes []
When check_readiness(repo_root) is called
Then not_ready_reasons is exactly
  ["comp-foo: no provenance for current spec state (spec_bundle_hash differs) — run hotdocs generate comp-foo"]
```
