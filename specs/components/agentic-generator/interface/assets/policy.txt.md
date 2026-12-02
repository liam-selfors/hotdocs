# Asset `sandbox/policy.txt`

Kind `container-policy` (`specs/architecture/asset-kind-container-policy.md`):
the options every model-written command runs under (`D404`). The file
is exactly these nine lines, in this order, each ending in `\n`:

```
--network=none
--read-only
--cap-drop=all
--security-opt=no-new-privileges
--memory=1g
--memory-swap=1g
--pids-limit=128
--cpus=2
--ulimit=nofile=256:256
```

Its surface:

```
--cap-drop
--cpus
--memory
--memory-swap
--network
--pids-limit
--read-only
--security-opt
--ulimit=nofile
```

Under it the probe reports `network` false, `root_mount` `"ro"`,
`bundle_writable` false, `work_writable` true, `cap_bnd`
`"0000000000000000"`, `no_new_privs` 1, `memory_max` 1073741824,
`swap_max` 0, `pids_max` 128, `cpu_max` `"200000 100000"`, `nofile`
`[256, 256]`, and `uid` the calling process's `os.getuid()` under
`podman`.
