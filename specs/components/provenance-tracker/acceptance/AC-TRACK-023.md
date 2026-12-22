# AC-TRACK-023

Covers: R-TRACK-021
Kind: generated-test

The module's `check_readiness` and `last_requirement_failures` are
replaced by recording fakes (`interface/cli.md`).

```gherkin
Given check_readiness returning ready true
When main runs with ["verify", "--model", "--repo-root=<repo_root>"],
  ["verify", "--changed", "--model=m"], ["verify", "--seed", "--format=json"]
  and ["verify", "--repo-root", "--rerun-on-env-drift"]
Then each returns 2, its first stderr line starts with "usage error: "
  and names the flag that has no value, and neither fake was called

When main runs with ["verify", "--model=--repo-root=x"], ["verify",
  "--model="] and ["verify", "--model", "-x"]
Then each returns 2, the first stderr lines are exactly
  "usage error: --model needs a model id, not '--repo-root=x'",
  "usage error: --model needs a model id, not ''" and
  "usage error: --model needs a model id, not '-x'", and neither fake was
  called
```
