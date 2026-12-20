# AC-UPLINK-012

Covers: R-UPLINK-007
Kind: generated-test

```gherkin
Given write_project(repo_root, "[]", None) (`testing.md`) and no lock
When sync(repo_root) is called
Then it returns {"written": [], "removed": []} and repo_root / "gen"
  does not exist (kind-python is not loaded without a lock)

Given write_project(repo_root, "[zz:comp-q]", None) and no lock
When sync(repo_root) is called
Then it raises UpstreamError with exactly
  "zz:comp-q: hotdocs.toml declares no upstream zz"

Given write_project(repo_root, '["Bad:thing"]', None) and no lock
When sync(repo_root) is called
Then it raises UpstreamError with exactly
  "Bad:thing is not <upstream>:comp-<slug>"

Given the upstream environment with hotdocs.toml's distribution changed
  to "nothere", and the kind-python stand-in
When sync(repo_root) is called
Then it raises UpstreamError with exactly
  "upstream up: nothere is not installed in the python environment",
  and no gen/up--foo directory exists
```
