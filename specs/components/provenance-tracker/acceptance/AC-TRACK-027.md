# AC-TRACK-027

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
In every scenario here comp-build's manifest has indirect_code
{"ledger-pipe": "sha256:p", "ledger": "sha256:old"}.

```gherkin
Given verify returns overall "fail" with one criterion "fail" whose
  failure_origin is "environment" and failure_detail.message "node not
  found", and every other criterion "pass"
When check_readiness(repo_root) is called
Then not_ready_reasons holds exactly "comp-build: 1 tests fail in
  this environment (node not found) — fix the environment and run
  hotdocs verify again"

Given verify returns overall "fail", every criterion "pass",
  interface_drift true and interface_drift_findings ["run(a) is
  documented, but gen/build/build.py defines run()"]
When check_readiness(repo_root) is called
Then not_ready_reasons holds exactly "comp-build: interface drift
  found; ledger, reached through conv, ledger-pipe, changed its code
  since the record — hotdocs generate comp-build regenerates it"

Given comp-build is sealed: current_sealed_key returns a key for it and
  check_sealed_provenance returns hit true
When check_readiness(repo_root) is called
Then verify was never called
```
