# R-KCP-007

**R-KCP-007** — The probe program, Python the module holds and writes
to `<root>/work/probe.py`, MUST print exactly one line, a JSON object
with exactly the keys of
`specs/architecture/asset-kind-container-policy.md` "Running criteria",
each computed inside the container as its table states:

- `network`: whether `os.listdir("/sys/class/net")` holds a name other
  than `lo`;
- `root_mount`: the first comma-separated part of the fourth field of
  the last `/proc/mounts` line whose second field is `/`;
- `bundle_writable`, `work_writable`: `open(<path>, "w")` succeeding,
  `False` on `OSError`;
- `cap_bnd` (a `str`) and `no_new_privs` (an `int`): the value after
  `CapBnd:` and `NoNewPrivs:` in `/proc/self/status`, stripped;
- `memory_max`, `swap_max`, `pids_max`: the file stripped, `"max"` kept
  as the string, else an `int`; `cpu_max`: the file stripped;
- `nofile`: `list(resource.getrlimit(resource.RLIMIT_NOFILE))`;
- `uid`: `os.getuid()`.

A file that cannot be read gives `None`. Under the policy `--network=none`,
`--read-only`, `--cap-drop=all`, `--security-opt=no-new-privileges`,
`--memory=512m`, `--memory-swap=512m`, `--pids-limit=64`, `--cpus=1`,
`--ulimit=nofile=256:256`, run with `podman`, the probe returns exactly
`{"network": False, "root_mount": "ro", "bundle_writable": False,
"work_writable": True, "cap_bnd": "0000000000000000", "no_new_privs": 1,
"memory_max": 536870912, "swap_max": 0, "pids_max": 64,
"cpu_max": "100000 100000", "nofile": [256, 256], "uid": os.getuid()}`.
