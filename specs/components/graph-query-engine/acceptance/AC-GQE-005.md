# AC-GQE-005

Covers: R-GQE-005
Kind: generated-test

```gherkin
Given the fixture corpus written under a temporary repo_root, plus
  verification/foo/.provenance.json holding {"component_id": "comp-foo",
  "spec_bundle_hash": "sha256:abc", "provenance_hit": false}
When load_views runs and component_provenance is queried
Then it has one row, whose component_id is "comp-foo", component_id_1
  "comp-foo", spec_bundle_hash "sha256:abc", provenance_hit False, and
  filename a string ending in "/verification/foo/.provenance.json"
```
