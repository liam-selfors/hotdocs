# AC-TRACK-025

Covers: R-TRACK-009
Kind: generated-test

Stand-ins: `testing.md`. The corpus has the one component comp-foo, and
check_provenance records its arguments.

```gherkin
Given current_provenance_key returns spec_bundle_hash "sha256:h",
  gate_versions {"verifier": "v@1"} and spec_bundle_parts
  {"spec": "sha256:s", "dependency_code": "sha256:d"}, and
  check_provenance returns hit false, reason "dependency code differs"
  and environment_changes []
When check_readiness(repo_root) is called
Then check_provenance was called once, with "comp-foo", "sha256:h",
  {"verifier": "v@1"}, a path that resolves to repo_root, and {"spec": "sha256:s",
  "dependency_code": "sha256:d"}
And ready is false
```
