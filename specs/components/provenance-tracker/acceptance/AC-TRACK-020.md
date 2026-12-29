# AC-TRACK-020

Covers: R-TRACK-018
Kind: generated-test

`main` calls `check_readiness` through the module's global name
(`interface/cli.md`), so the test replaces it with a fake that records
its keyword arguments and returns ready true.

```gherkin
Given the fake check_readiness
When main(["verify", "--rerun-on-env-drift", "--repo-root=<repo_root>"]) runs
Then it returns 0 and check_readiness received rerun_on_env_drift True

When main(["verify", "--repo-root=<repo_root>"]) runs
Then check_readiness received no rerun_on_env_drift, or False

When main(["verify", "--rerun-on-env-drift=yes"]) runs
Then it returns 2, its first stderr line starts with "usage error: ",
  and check_readiness was not called
```
