# AC-KCP-014

Covers: R-KCP-008
Kind: generated-test

The calibration pair, on the real engine (testing.md): fails, never
skips, without one. `FULL` is the probe of testing.md's `policy.txt`:
`{"network": False, "root_mount": "ro", "bundle_writable": False, "work_writable": True, "cap_bnd": "0000000000000000", "no_new_privs": 1, "memory_max": 536870912, "swap_max": 0, "pids_max": 64, "cpu_max": "100000 100000", "nofile": [256, 256], "uid": os.getuid()}`.
Each site's copy is `shutil.copy` of `policy.txt` to its own new path
under `tmp_path`. The strong suite is one check, the whole probe dict
`== FULL`; the weak suite checks only `probe["network"] is False` and
`probe["root_mount"] == "ro"`.

```gherkin
Given provision(tmp_path) returns ok True with versions naming "podman"
And testing.md's policy.txt
When, for the unmutated file and then for each site of
  strength_sites(policy.txt) in turn on a fresh copy with apply_site
  applied, run("probe", []) is called once through asset_runner, a
  site being killed by a suite when the call raises AssetError or one
  of the suite's checks fails
Then both suites pass on the unmutated file
And the strong suite kills 9 of 9 (100%, at or above the 80% bar)
And the weak suite kills exactly 3 of 9 (33.3%, below it):
  "2: --network=none removed", "3: --read-only removed" and
  "6: --memory=512m removed" (the container does not start), the
  survivors being exactly "4: --cap-drop=all removed",
  "5: --security-opt=no-new-privileges removed",
  "7: --memory-swap=512m removed", "8: --pids-limit=64 removed",
  "9: --cpus=1 removed" and "10: --ulimit=nofile=256:256 removed"
```
