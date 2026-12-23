# AC-GATE-024

Covers: R-GATE-017
Kind: generated-test

current_sealed_key returns a SealedKey for comp-foo (`testing.md`'s
stand-ins), and every stand-in records its calls.

```gherkin
Given check_sealed_provenance returns hit true, reason None and
  verification_report {"overall": "pass"}
When run_component_gates("comp-foo", repo_root, "m", reverify_only=True)
  is called
Then provenance_hit is true, blocked is false, verification is
  {"overall": "pass"}, and verify, make_closures, both scans and
  write_sealed_provenance were never called

Given instead check_sealed_provenance returns hit false and reason
  "source_hash differs"
When it is called the same way
Then verify and write_sealed_provenance were each called once

Given the hit result again
When run_component_gates("comp-foo", repo_root, "m") is called without
  reverify_only
Then verify and write_sealed_provenance were each called once
```
