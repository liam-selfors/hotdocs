# AC-GATE-029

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
differs", code_changes [] and notes []. `call()` is
run_component_gates("comp-foo", repo_root, None, reverify_only=True).
NOAUTHOR is "test authoring failed: none: no test author".

```gherkin
Given verify returns overall "fail" with the one criterion AC-FOO-001
  "fail", its failure_origin "test" and its failure_detail.message
  NOAUTHOR
When call() is made
Then verify was called once, blocked is true, block_reason is
  "model_needed", verification, license_scan and secret_scan are None,
  notes is ["comp-foo needs a model to re-verify AC-FOO-001: pass --model=<provider>:<model>"]
  (the angle brackets are literal), and write_provenance was
  never called

Given instead the report has a second criterion AC-FOO-003 "fail" with
  failure_origin "implementation" and failure_detail.message "boom"
When call() is made
Then block_reason is "reverify_failed", verification is verify's report
  and notes is []

Given instead verify returns overall "fail" with no criterion "fail" and
  a mutation_score below its mutation_threshold
When call() is made
Then block_reason is "reverify_failed"

Given current_sealed_key returns a SealedKey for comp-foo,
  check_sealed_provenance returns hit false and reason "source_hash
  differs", and verify returns overall "pass"
When call() is made
Then verify was called once with exactly the arguments ("comp-foo",
  repo_root), make_closures and criterion_headers were never called,
  write_sealed_provenance was called once and blocked is false

Given the same sealed component, and
  specs/components/foo/acceptance/AC-FOO-002.md written like
  AC-FOO-001.md but with the line "Kind: llm-judge"
When call() is made
Then blocked is true, block_reason is "model_needed", miss_reason is
  None, notes is ["comp-foo needs a model to re-verify AC-FOO-002: pass --model=<provider>:<model>"],
  and make_closures, verify, both scans and write_sealed_provenance were
  never called
```
