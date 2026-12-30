# AC-TRACK-028

Covers: R-TRACK-023
Kind: generated-test

Stand-ins: `testing.md`. The corpus has the one component comp-foo,
with `specs/components/foo/testing.md` holding any text and the
generated-test criteria AC-FOO-001 and AC-FOO-002. check_provenance is a
passing hit. current_provenance_key gives indirect_code {} and
testing_hash "sha256:new". A spec-bundle-assembler stand-in's
`criterion_headers` records its calls and returns {"AC-FOO-001": "#
hotdocs-criterion: sha256:" + 64 "1"s, "AC-FOO-002": "#
hotdocs-criterion: sha256:" + 64 "2"s}. A verifier-orchestrator
stand-in's `verify` records any call. `gen/foo/.provenance.json` holds
indirect_code {} and the testing_hash a scenario names.

```gherkin
Given the manifest's testing_hash is "sha256:old"
When check_readiness(repo_root) is called
Then ready is false, not_ready_reasons holds exactly "comp-foo:
  testing.md or a file on its Uses: line changed since the record —
  hotdocs generate comp-foo re-authors its stale tests", and neither
  criterion_headers nor verify was called

Given the manifest has no testing_hash key, and
  verification/foo/generated-test/test_ac_foo_001.py and
  test_ac_foo_002.py each start with the header criterion_headers
  gives for it
When check_readiness(repo_root) is called
Then criterion_headers was called once, with "comp-foo", ready is
  true, and notes is exactly ["1 records predate testing hashes;
  hotdocs generate --reverify-only --all-stale refreshes them without a
  model, and verify is faster after that"]

Given the manifest has no testing_hash key, test_ac_foo_001.py starts
  with its header, and test_ac_foo_002.py does not exist
When check_readiness(repo_root) is called
Then ready is false, not_ready_reasons holds exactly "comp-foo: tests
  stale (AC-FOO-002) — hotdocs generate comp-foo re-authors them",
  verify was never called, and notes is []

Given the manifest's testing_hash is "sha256:new"
When check_readiness(repo_root) is called
Then criterion_headers was never called and ready is true

Given the manifest has no testing_hash key and no testing.md exists
When check_readiness(repo_root) is called
Then criterion_headers was never called and ready is true
```
