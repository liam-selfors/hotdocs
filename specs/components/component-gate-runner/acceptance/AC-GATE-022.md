# AC-GATE-022

Covers: R-GATE-017
Kind: generated-test

The repo_root holds the committed manifest that `testing.md`'s section
"The committed manifest" gives. It also holds
gen/foo/foo.py and verification/foo/generated-test/test_ac_foo_001.py,
each "x = 1", and specs/components/foo/acceptance/AC-FOO-001.md with the
line "Kind: generated-test", so `R-GATE-015` keeps that test. Every
check_provenance result has code_changes [] unless a scenario says
otherwise. The assemble and run_attempts stand-ins
record any call and then raise AssertionError("generation called"). G
is every file under gen/foo/ and verification/foo/ with its bytes,
taken before each call. In every scenario, assemble and run_attempts
must never have been called.

```gherkin
Given check_provenance returns hit false, reason "hash formula differs",
  and verify returns overall "pass" and the scans {"blocked": false}
  and {"flagged": false}
When run_component_gates("comp-foo", repo_root, "m", reverify_only=True)
  is called
Then reverified is true, blocked is false, miss_reason is
  "hash formula differs" and write_provenance was called once

Given instead verify returns overall "fail"
When it is called the same way
Then blocked is true, block_reason is "reverify_failed", miss_reason is
  "hash formula differs", verification is verify's report,
  write_provenance was never called, and the files are exactly G

Given instead check_provenance returns reason "spec_bundle_hash differs",
  or reason "tests differ" with code_changes ["gen/foo/foo.py"], or
  reason "no manifest"
When it is called the same way
Then blocked is true, block_reason is "reverify_refused", miss_reason is
  that reason, verification is None, verify and write_provenance were
  never called, and the files are exactly G

Given instead a short-circuiting hit
When it is called the same way
Then provenance_hit is true and blocked is false
```
