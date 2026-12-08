# Library

One module file, `kind_container_policy.py`, never a package.

```
KIND: str                        # "container-policy"
GATE_VERSION: str                # "kind-container-policy@1.0.0"
CONTAINER_ENGINES: tuple[str, ...]  # ("podman", "docker")
PROBE_IMAGE: str                 # "docker.io/library/python:3.13-slim"
TIMEOUT_SECONDS: int             # 30
class AssetError(Exception)
layout_errors(asset_file: Path) -> list[str]
surface(asset_file: Path) -> dict
provision(repo_root: Path) -> ProvisionResult
asset_runner(asset_file: Path) -> Callable[[str, list], object]
strength_sites(asset_file: Path) -> list[StrengthSite]
apply_site(asset_file: Path, site: StrengthSite) -> None
guidance() -> dict  # {"generator": str, "test_author": str}
```

Implements: `specs/architecture/asset-kinds.md`, `specs/architecture/asset-kind-container-policy.md`

`surface` returns `{"names": [str, ...]}`. `ProvisionResult` and
`StrengthSite` are plain `dict`s (`interface/data/`). Every path is a
`pathlib.Path`. `CONTAINER_ENGINES` and `TIMEOUT_SECONDS` are read from
the module's globals at call time, so a test may replace either with
`monkeypatch.setattr`.

## Reading the policy

The file's bytes are decoded as UTF-8 with no newline translation and
split with `str.splitlines()`; line `<n>` is the `<n>`th piece, counted
from 1. Each line is stripped; an empty one, or one starting `#`, is
skipped. Every other line must fully match (`re.fullmatch`) one of:

| Option name | Pattern |
| --- | --- |
| `--network` | `--network=none` |
| `--read-only` | `--read-only` |
| `--cap-drop` | `--cap-drop=all` |
| `--security-opt` | `--security-opt=no-new-privileges` |
| `--memory` | `--memory=[0-9]+[kmg]` |
| `--memory-swap` | `--memory-swap=[0-9]+[kmg]` |
| `--pids-limit` | `--pids-limit=0*[1-9][0-9]*` |
| `--cpus` | `--cpus=[0-9]+(\.[0-9]+)?` |
| `--ulimit=nofile` | `--ulimit=nofile=[0-9]+:[0-9]+` |

A line matching none is `line <n>: option not allowed: <stripped line>`;
a line whose option name an earlier line already set is
`line <n>: duplicate <option name>`. The policy's **options** are its
valid lines, stripped, in file order.

## Finding the engine

For each name in `CONTAINER_ENGINES`, in order: `shutil.which(name)` at
call time (so it follows `os.environ["PATH"]` as it is then); when found,
`<found path> --version` runs. The name is usable when that exits 0 and
the first match of `[0-9]+(\.[0-9]+)+` in its stdout, its first two
numbers compared as integers, is at least the minimum for its **kind**,
the first word of that stdout lowercased: `podman` 4.0, `docker` 24.0;
any other kind is never usable. A name may be a program name or a path.
The **engine** is the first usable name: its
found path runs every later command, `<engine>` in messages and the
key of `versions` is its kind, and its version is that match (`6.2.1` from `podman version
6.2.1`, `27.3.1` from `Docker version 27.3.1, build 1a2b3c4`). With no
usable name the message is
`container-policy needs podman >= 4.0 or docker >= 24.0`.

## Engine processes

Every engine command runs with `subprocess.run`, its argument list as
stated (the found path first), the caller's environment unchanged (the
engine needs `HOME` to reach its machine), stdout and stderr captured
separately as text. `--version`, `info` and `image inspect` each give up
after 30 seconds, which counts as a non-zero exit; `pull` gives up after
600 seconds; a probe run after `TIMEOUT_SECONDS`. A command's **last
line** is the last non-empty line of its stderr, else of its stdout,
stripped, else `<engine> exited <code>`.

## The probe's run command

`run("probe", [])` runs exactly these arguments, `<root>` being
`tempfile.mkdtemp()` as returned (not resolved) and `<name>`
`"hotdocs-" + secrets.token_hex(6)`:

```
<found path> run --rm --name <name> --pull=never
<each option, in file order>
--userns=keep-id                        (podman; for docker: --user=<os.getuid()>:<os.getgid()>)
--volume=<root>/bundle:/sandbox/bundle:ro
--volume=<root>/work:/sandbox/work
--volume=<root>/tmp:/sandbox/tmp
--workdir=/sandbox
--env=HOME=/sandbox/tmp
--env=TMPDIR=/sandbox/tmp
docker.io/library/python:3.13-slim
python /sandbox/work/probe.py
```

one list element per word shown (`--name` and `<name>` are two).
