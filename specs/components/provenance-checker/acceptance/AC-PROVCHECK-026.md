# AC-PROVCHECK-026

Covers: R-PROVCHECK-005
Kind: generated-test

```gherkin
Given a repo_root with `testing.md`'s key stand-ins, whose assemble's
  object instead has indirect_code {"ledger": "sha256:l"} and
  testing_hash "sha256:t"
When k = current_provenance_key("comp-foo", repo_root) is called
Then k.indirect_code == {"ledger": "sha256:l"} and type(k.indirect_code)
  is dict, and k.testing_hash == "sha256:t"
```
