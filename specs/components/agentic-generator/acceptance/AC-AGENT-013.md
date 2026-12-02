# AC-AGENT-013

Covers: R-AGENT-010
Kind: generated-test

```gherkin
Given the real engine
When asset_runner("sandbox/policy.txt")("probe", []) is called
Then it returns exactly {"network": false, "root_mount": "ro",
  "bundle_writable": false, "work_writable": true,
  "cap_bnd": "0000000000000000", "no_new_privs": 1,
  "memory_max": 1073741824, "swap_max": 0, "pids_max": 128,
  "cpu_max": "200000 100000", "nofile": [256, 256], "uid": <u>},
  <u> being the test process's os.getuid()
```
