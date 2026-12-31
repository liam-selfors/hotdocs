# AC-TRACK-026

Covers: R-TRACK-022
Kind: generated-test

Stand-ins: `testing.md`. The corpus has comp-build (`depends_on:
[comp-conv, comp-other]`), comp-conv (`depends_on: [comp-ledger-pipe]`),
comp-ledger-pipe (`depends_on: [comp-ledger]`), comp-ledger and
comp-other, each with no `testing.md`. check_provenance is a passing hit
for every component. current_provenance_key gives comp-build
indirect_code {"ledger-pipe": "sha256:p", "ledger": "sha256:new"} and
testing_hash "sha256:t", and every other component indirect_code {}.
`gen/build/.provenance.json` holds testing_hash "sha256:t" and the
indirect_code a scenario names; no other component has a manifest.
A verifier-orchestrator stand-in's `verify` records its arguments and
keyword arguments and returns the report a scenario names.
`R-TRACK-023` changes nothing here: no component has a `testing.md`,
and comp-build's testing_hash equals the key's.

```gherkin
Given comp-build's manifest has indirect_code {"ledger-pipe":
  "sha256:p", "ledger": "sha256:old"}, and verify returns overall
  "fail" with two criteria "fail" (failure_origin "implementation")
When check_readiness(repo_root) is called
Then verify was called exactly once, for "comp-build", with
  mutate=False and no judge or test author, ready is false, and
  not_ready_reasons holds exactly "comp-build: 2 tests fail; ledger,
  reached through conv, ledger-pipe, changed its code since the
  record — hotdocs generate --reverify-only comp-build settles it once
  they pass", the dash U+2014, and components["comp-build"]["rerun"]
  is {"verification_report": <that report>}

Given the same manifest, and verify returns overall "pass" with one
  criterion "pass" and one "skipped"
When check_readiness(repo_root) is called
Then ready is true, not_ready_reasons is [], and notes is exactly
  ["comp-build: ready on a rerun of its committed tests; 1 criteria
  that need a model were not run (D437)"]

Given comp-build's manifest has no indirect_code key, and verify
  returns overall "pass" with every criterion "pass"
When check_readiness(repo_root) is called
Then verify was called once, ready is true, and notes is exactly
  ["1 records predate indirect dependency hashes; hotdocs generate
  --reverify-only --all-stale refreshes them without a model"]

Given comp-build's manifest has indirect_code equal to the key's
When check_readiness(repo_root) is called
Then verify was never called and ready is true
```
