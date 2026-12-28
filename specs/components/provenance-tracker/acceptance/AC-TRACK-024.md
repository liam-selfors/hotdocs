# AC-TRACK-024

Covers: R-TRACK-024
Kind: generated-test

Any faked provenance-checker provides current_sealed_key (returning None),
current_provenance_key, check_provenance and check_sealed_provenance
(`interface/library.md`); the corpus has the one component comp-foo,
with no `testing.md`. current_provenance_key returns an `indirect_code`
of `{}`, and the committed manifest `gen/foo/.provenance.json` holds
`indirect_code` `{}`. No secret-scanner finding is planted.

```gherkin
Given check_provenance returning hit false, reason "environment unavailable",
  environment_error "container-policy environment: podman is not running",
  verification_report {"overall": "pass"} and license_scan
  {"blocked": false}
When check_readiness(repo_root) is called
Then not_ready_reasons is [], ready is true, and notes is exactly
  ["comp-foo: ready, environment not rechecked here (container-policy environment: podman is not running)"]

Given the same, with no environment_error field
Then notes is exactly
  ["comp-foo: ready, environment not rechecked here (unknown error)"]

Given the same, with verification_report {"overall": "fail"}
Then ready is false, not_ready_reasons has one entry starting
  "comp-foo: ", and notes is []

Given the first result, the corpus also holding comp-mid (depends_on
  [comp-bar]) and comp-bar, comp-foo's depends_on being [comp-mid],
  check_provenance returning for comp-mid and comp-bar hit true,
  verification_report {"overall": "pass"} and license_scan
  {"blocked": false}, their keys' and manifests' indirect_code {}, and
  comp-foo's key's indirect_code {"bar": "sha256:1"} while its
  manifest's is {}
When check_readiness(repo_root) is called
Then verifier-orchestrator's verify is not called, ready is false, and
  not_ready_reasons is exactly
  ["comp-foo: environment unavailable (container-policy environment: podman is not running) — bar, reached through mid, changed its code since the record, and its tests can't run again here; run hotdocs verify again once the environment works"]
```
