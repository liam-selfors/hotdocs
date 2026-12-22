# AC-TRACK-024

Covers: R-TRACK-017
Kind: generated-test

Any faked provenance-checker provides current_sealed_key (returning None),
current_provenance_key, check_provenance and check_sealed_provenance
(`interface/library.md`); the corpus has the one component comp-foo.

```gherkin
Given check_provenance returning hit false, reason "environment unavailable",
  environment_changes [] and environment_error
  "browser environment: launching chromium failed: exit code 1"
When check_readiness(repo_root) is called
Then not_ready_reasons is exactly
  ["comp-foo: environment unavailable (browser environment: launching chromium failed: exit code 1) — the record was not compared; run hotdocs verify again once the environment works"]

Given the same, with no environment_error field
When check_readiness(repo_root) is called
Then the entry is exactly
  "comp-foo: environment unavailable (unknown error) — the record was not compared; run hotdocs verify again once the environment works"
```
