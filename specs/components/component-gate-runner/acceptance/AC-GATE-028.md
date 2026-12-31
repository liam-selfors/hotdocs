# AC-GATE-028

Covers: R-GATE-021
Kind: generated-test

Stand-ins: `testing.md`. The repo_root holds the committed manifest
(`testing.md`), gen/foo/foo.py holding "x = 1", and
specs/components/foo/acceptance/AC-FOO-001.md holding `# AC-FOO-001`, a
blank line, `Covers: R-FOO-001` and `Kind: generated-test`, so
`R-GATE-015` keeps its test. H1 is "# hotdocs-criterion: sha256:"
followed by 64 "1"s, and criterion_headers returns {"AC-FOO-001": H1}.
verification/foo/generated-test/test_ac_foo_001.py starts with the line
H1. check_provenance returns a miss with reason "hash formula
differs", code_changes [] and notes ["n1"], and verify returns overall
"pass" with no failing criterion. G is every file under gen/foo/ and
verification/foo/ with its bytes, taken before each call. `call(M)` is
run_component_gates("comp-foo", repo_root, M, reverify_only=True).

```gherkin
Given that repo_root
When call(None) is made
Then make_closures was never called, verify was called once with exactly
  the arguments ("comp-foo", repo_root), reverified is true, blocked is
  false, miss_reason is "hash formula differs", notes is ["n1"], and
  write_provenance was called once

Given instead test_ac_foo_001.py starts with
  "# hotdocs-criterion: sha256:" and 64 "0"s, and
  specs/components/foo/acceptance/AC-FOO-002.md is a criterion written
  like AC-FOO-001.md but with the line "Kind: llm-judge"
When call(None) is made
Then blocked is true, reverified is false, block_reason is
  "model_needed", miss_reason is "hash formula differs", verification,
  license_scan and secret_scan are None, notes is ["n1", "comp-foo needs a model to re-verify AC-FOO-001, AC-FOO-002: pass --model=<provider>:<model>"]
  (the angle brackets are literal), make_closures, verify, both
  scans and write_provenance were never called, and the files are
  exactly G

Given the same files
When call("m") is made
Then make_closures was called once, criterion_headers was never called,
  verify was called once with make_closures' judge and test author, and
  reverified is true

Given the same files, but test_ac_foo_001.py does not exist and there
  is no AC-FOO-002.md
When call(None) is made
Then block_reason is "model_needed" and the last of notes names
  AC-FOO-001 only

Given the same files as in the second scenario, and check_provenance
  returns reason "spec_bundle_hash differs" instead
When call(None) is made
Then block_reason is "reverify_refused", miss_reason is
  "spec_bundle_hash differs" and notes is ["n1"]
```
