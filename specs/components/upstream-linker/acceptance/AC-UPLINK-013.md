# AC-UPLINK-013

Covers: R-UPLINK-007
Kind: generated-test

`main` and `interface/cli.md`. Output is read with pytest's `capsys`.

```gherkin
Given the upstream environment and the kind-python stand-in (`testing.md`)
When main(["upstream", "sync", "--repo-root", str(repo_root)]) runs
Then it returns 0 and stdout's lines are exactly
  ["wrote gen/up--foo/up__foo.py", "upstream shims: 1 current"]

When main(["upstream", "sync", "--repo-root=" + str(repo_root)]) runs again
Then it returns 0 and stdout's lines are exactly ["upstream shims: 1 current"]

Given an empty directory repo_root / "gen" / "old--thing"
When main runs the same arguments
Then stdout's lines are exactly
  ["removed gen/old--thing", "upstream shims: 1 current"]

Given hotdocs.toml's distribution changed to "nothere"
When main runs the same arguments
Then it returns 3, stdout is empty, and stderr's one line is exactly
  "upstream sync: upstream up: nothere is not installed in the python environment"

Given the arguments ["upstream", "sync", "--bogus"], then
  ["upstream", "sync", "--repo-root"], then ["upstream", "link"], then
  ["sync"]
When main runs each
Then each returns 2 and stderr's first line starts "usage error: "
```
