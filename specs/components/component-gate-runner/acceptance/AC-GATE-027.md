# AC-GATE-027

Covers: R-GATE-020
Kind: generated-test

Stand-ins: `testing.md`. comp-foo has `specs/components/foo/testing.md`
and the generated-test criteria AC-FOO-001 and AC-FOO-002, each
`specs/components/foo/acceptance/<id>.md` holding `# <id>`, a blank
line, `Covers: R-FOO-001` and `Kind: generated-test`, so `R-GATE-015`
removes neither test.
check_provenance returns a short-circuiting hit. current_provenance_key
gives indirect_code {} and testing_hash "sha256:new". The committed
manifest is `testing.md`'s, plus indirect_code {} and the testing_hash
a scenario names. The spec-bundle-assembler stand-in's
`criterion_headers` returns {"AC-FOO-001": H1, "AC-FOO-002": H2}, H1
and H2 being "# hotdocs-criterion: sha256:" followed by 64 "1"s and 64
"2"s. verification/foo/generated-test/test_ac_foo_001.py starts with
H1; test_ac_foo_002.py starts with "# hotdocs-criterion: sha256:" and
64 "0"s and holds the line "OLD_TEST_MARK".

```gherkin
Given the manifest's testing_hash is "sha256:old", and verify returns
  overall "pass"
When run_component_gates("comp-foo", repo_root, "m") is called
Then stderr has the line "comp-foo: tests stale (AC-FOO-002): testing.md
  or a file on its Uses: line changed since the record; authoring them
  again", make_closures was called before verify, test_ac_foo_002.py
  existed, holding "OLD_TEST_MARK", when verify was called, reverified
  is true, miss_reason is "tests stale: AC-FOO-002", and run_attempts
  was never called

Given the same, and verify returns overall "fail" with AC-FOO-002
  "fail" (failure_origin "implementation") and AC-FOO-001 "pass"
When run_component_gates("comp-foo", repo_root, "m") is called
Then stderr has the line "comp-foo: freshly authored tests fail
  against the committed code: AC-FOO-002; regenerating" before
  run_attempts was called, run_attempts was called once, and notes
  holds that line's text

Given the manifest's testing_hash is "sha256:old"
When run_component_gates("comp-foo", repo_root, None,
  reverify_only=True) is called
Then blocked is true, block_reason is "reverify_refused", miss_reason
  is "tests stale: AC-FOO-002", verify was never called, and
  test_ac_foo_002.py still holds "OLD_TEST_MARK"

Given the manifest has no testing_hash key, and test_ac_foo_002.py
  starts with H2
When run_component_gates("comp-foo", repo_root, None,
  reverify_only=True) is called
Then verify was never called, write_provenance was called once with
  testing_hash "sha256:new", reverified is true and miss_reason is
  "testing hash differs"
```
