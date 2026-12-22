# AC-UPLINK-011

Covers: R-UPLINK-007
Kind: generated-test

`SHIM` is `"gen/up--foo/up__foo.py"`.

```gherkin
Given the upstream environment and the kind-python stand-in
  (`testing.md`), and a directory repo_root / "gen" / "old--thing"
  holding a file x.py
When sync(repo_root) is called
Then it returns exactly {"written": [SHIM], "removed": ["gen/old--thing"]},
  repo_root / SHIM holds exactly shim_source("up", "upfoo", "foo") as
  UTF-8, gen/old--thing no longer exists, gen/kind-python still exists,
  and the stand-in logged exactly one call, str(repo_root)
And check(repo_root) then returns []

When sync(repo_root) is called again
Then it returns exactly {"written": [], "removed": []}

Given the shim file overwritten with "x"
When sync(repo_root) is called
Then it returns {"written": [SHIM], "removed": []} and the file holds
  the shim text again

Given the stand-in's provision returning ok False with reason
  "python environment: requirements.lock does not pin pytest", and the
  shim file removed
When sync(repo_root) is called
Then it raises UpstreamError with exactly that reason, and the shim file
  does not exist
```
