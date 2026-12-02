---
id: arch-asset-kind-container-policy
title: Asset kind container-policy
status: draft
owners: [pipeline-team]
depends_on: []
---

# Asset kind `container-policy`

The options a container engine runs untrusted code under: no network,
a read-only image, no capabilities, and limits on memory, processes and
CPU (`D404`). The container sees only what the caller mounts, so
nothing else on the host is readable. `comp-kind-container-policy` is
its adapter; `agentic-generator` runs model-written code under its own
policy (`specs/architecture/agent-sandbox.md`).

## Layout

The asset is one UTF-8 file, usually `sandbox/policy.txt`, one option
per line. Each line is stripped of surrounding whitespace first; a
blank line or one starting `#` is skipped, and `<n>` below counts every
line, skipped ones included, from 1. Every option is one of these, each
at most once:

| Option | Value |
| --- | --- |
| `--network=none` | |
| `--read-only` | |
| `--cap-drop=all` | |
| `--security-opt=no-new-privileges` | |
| `--memory=<n><unit>`, `--memory-swap=<n><unit>` | `<n>` digits, `<unit>` `k`, `m` or `g` |
| `--pids-limit=<n>` | `<n>` digits, at least 1 |
| `--cpus=<n>` | digits, optionally `.` and digits |
| `--ulimit=nofile=<soft>:<hard>` | digits |

`layout_errors` returns `["parse error: not UTF-8"]` alone for a file
that is not UTF-8, else per line in order `line <n>: option not
allowed: <line>` or `line <n>: duplicate <option name>` (the text before
any `=`, or `--ulimit=nofile`); an empty list means valid. Anything
that would widen access, a mount (a tmpfs included), a device, a capability added,
`--privileged`, another network, the host's namespaces, an environment
variable or a user, is not allowed: the caller alone adds those.

## Environment

A container engine: `podman`, minimum 4.0, version from
`podman --version` (`podman version 6.2.1` reports `6.2.1`), else
`docker`, minimum 24.0 (`Docker version 27.3.1, build ...` reports
`27.3.1`): the first found on `PATH` whose version meets its minimum,
and `<engine> info` must exit 0. An engine's kind, `podman` or `docker`,
is the first word of its `--version` output lowercased, whatever the
program's name or path; the run command's user option and `<engine>` in
messages follow the kind.
`provision` reports `container-policy needs podman >= 4.0 or docker >=
24.0` when neither is usable by version, and `container-policy
environment: <engine> is not running` when `info` fails. Unless
`<engine> image inspect <image>` exits 0, it pulls the **probe image**,
always `docker.io/library/python:3.13-slim` (the probe needs no
particular Python, and the process that provisions and the one that
runs criteria may run different ones), with `<engine> pull`, the one
step allowed the network, reporting `container-policy environment: pull
failed: <last line>`. `versions` is `{<engine>: <version>}`; no lockfile.

## Surface

The option names the policy sets, each written as in Layout's first
column up to any `=` (`--network`, `--ulimit=nofile`). The interface
file lists one per line in a fenced block. `surface(asset_file)["names"]`
is the sorted list.

## Running criteria

The **run command** for a policy, a directory `<root>` and a command is,
in order: `<engine> run --rm --name <name> --pull=never`; each policy
option in file order; `--userns=keep-id` for `podman`, or
`--user=<uid>:<gid>` of the calling process for `docker`; one
`--volume=<root>/<d>:/sandbox/<d>` per directory `<d>` the caller lists,
with `:ro` for read-only ones; `--workdir=/sandbox`;
`--env=HOME=/sandbox/tmp`, `--env=TMPDIR=/sandbox/tmp` and the caller's
other `--env=` values; the image; the command. `<name>` is
`hotdocs-<12 random hex digits>`; after the time limit the caller runs
`<engine> rm --force <name>`.

`asset_runner(path)` returns `run(entry, args)`. The one entry is
`probe`: `run("probe", [])` writes the adapter's probe program to
`<root>/work/probe.py` in a new temporary `<root>` (`tempfile.mkdtemp()`,
which on macOS is under `/var/folders`, a path `podman machine` and
Docker Desktop share by default; removed afterwards) also holding empty
`bundle/` (read-only) and `tmp/`, runs `python /sandbox/work/probe.py`
in the probe image with the run command, and returns the JSON object on
the last non-empty line it prints:

| Key | Value inside the container |
| --- | --- |
| `network` | true when `/sys/class/net` names an interface other than `lo` |
| `root_mount` | the first option of the last `/proc/mounts` line whose mount point is `/`: `"ro"` or `"rw"` |
| `bundle_writable`, `work_writable` | true when opening `/sandbox/bundle/x`, `/sandbox/work/x` for writing succeeds, false when it raises `OSError` |
| `cap_bnd` | `CapBnd` from `/proc/self/status`, a 16-digit hex string |
| `no_new_privs` | `NoNewPrivs` from `/proc/self/status`, an integer |
| `memory_max`, `swap_max`, `pids_max` | `/sys/fs/cgroup/memory.max`, `memory.swap.max`, `pids.max`: an integer, or `"max"` |
| `cpu_max` | `/sys/fs/cgroup/cpu.max` stripped |
| `nofile` | `[soft, hard]` of `RLIMIT_NOFILE` |
| `uid` | `os.getuid()` |

`uid` is the calling process's own uid for both engines. A file that
cannot be read gives `null`. A non-zero exit raises `AssetError` with
the last non-empty line of the engine's stderr, else of its stdout
(`podman` prints `Error: ... cannot set swap limit without the memory
limit ...` and exits 126 for `--memory-swap` without `--memory`); after 30 seconds,
`AssetError("timed out after 30 seconds")`; another entry,
`AssetError("no entry <entry>")`.

    run = asset_runner("sandbox/policy.txt")
    run("probe", [])["network"]  # -> False

## Strength check

Perturbation. Each option line, in file order, is one site: the mutant
deletes that line. Its `description` is `<n>: <option> removed`, `<n>`
the line's number as Layout counts it and `<option>` the stripped line
(`2: --network=none removed`).

## Test author guidance

Call the policy only through the `asset_runner` fixture:
`probe = asset_runner("<declared path>")("probe", [])`, then compare
`probe` with one exact expected dict, every key Running criteria lists,
written out in the test, `uid` as `os.getuid()`: each option the interface names moves exactly
one key (`--memory=512m` makes `memory_max` 536870912, `--cpus=1` makes
`cpu_max` `"100000 100000"`). Never read the policy file's lines and
never start `podman` or `docker` yourself. A run takes about a second:
call the probe once per test.

## Generator guidance

Write one option per line, exactly as the interface lists them, in
Layout's spelling, with no comments and no option the interface does
not list.
