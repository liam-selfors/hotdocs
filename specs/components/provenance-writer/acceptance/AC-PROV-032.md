# AC-PROV-032

Covers: R-PROV-027
Kind: generated-test

```gherkin
Given the minimal valid inputs of provenance-writer-fixtures.md's
  Required inputs, plus indirect_code {"ledger": "sha256:l"} and
  testing_hash "sha256:t"
When write_provenance("comp-foo", inputs, repo_root) is called
Then both written manifests have indirect_code {"ledger": "sha256:l"}
  and testing_hash "sha256:t", and each validates against
  schemas/manifest.schema.json

Given the same inputs without indirect_code and testing_hash
When write_provenance is called the same way
Then both have indirect_code null and testing_hash null, and each
  validates against schemas/manifest.schema.json
```
