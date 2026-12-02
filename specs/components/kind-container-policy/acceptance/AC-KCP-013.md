# AC-KCP-013

Covers: R-KCP-007
Kind: generated-test

Real engine (testing.md): fails, never skips, without one.

```gherkin
Given provision(tmp_path) returns ok True with versions naming
  "podman" (the engine where these criteria are verified)
And testing.md's policy.txt and run = asset_runner(<its path>)
When run("probe", []) is called once
Then the result is exactly
  {"network": False, "root_mount": "ro", "bundle_writable": False,
   "work_writable": True, "cap_bnd": "0000000000000000",
   "no_new_privs": 1, "memory_max": 536870912, "swap_max": 0,
   "pids_max": 64, "cpu_max": "100000 100000", "nofile": [256, 256],
   "uid": os.getuid()}
```
