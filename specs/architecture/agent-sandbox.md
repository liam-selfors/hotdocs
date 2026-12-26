---
id: arch-agent-sandbox
title: Agent Sandbox
status: draft
owners: [pipeline-team]
depends_on: []
---

# Agent Sandbox

## Purpose

The exact rules for the directory an agentic generation works in, the
tools it gets, and how code the model writes is run, so that the model
sees only its spec bundle and nothing it runs can reach the network,
the repository, or a credential.

## Layout

One directory made by `tempfile.mkdtemp(prefix="hotdocs-agent-")`, its
real path `<root>`, holding exactly:

- `bundle/`: one file per `(title, text)` pair of `generator`'s
  `render_prompt_sections(bundle, retry_feedback)`, named
  `<NN>-<slug>.md` (`NN` the 1-based position, two digits; `slug` the
  title lowercased, each run of characters other than `a-z0-9` replaced by
  one `-`, leading and trailing `-` removed), holding the text. Every file
  is mode `0o444` and the directory `0o555`.
- `work/`: empty; the candidate, laid out as `generator`'s `R-GEN-015`
  says (`<module>.py` or `<module>/__init__.py` and other files).
- `scratch/`: empty; the model's own tests. Never kept.
- `tmp/`: the run's `TMPDIR` and `HOME`.

Nothing else from the repository is ever copied in.

## Paths

A tool's `path` argument is relative to `<root>`, written with `/`. It
is rejected, with the error result `path not allowed: <path>`, when it
is empty or absolute, has a `..` part, has a first part that is not
`bundle`, `work` or `scratch` (only `work` and `scratch` for a write or
delete), passes through a symbolic link at any level, or resolves by
`os.path.realpath` outside `<root>`.

## Tools

The tools are given to the model in this table's order. Each tool's
result is text, cut to its first 8192 characters followed by
`\n[truncated]` when longer.

| Tool | Arguments | Result |
| --- | --- | --- |
| `list_files` | `path` (a directory) | every file at any depth under `path`, one per line as its path relative to `<root>` written with `/` (e.g. `bundle/01-spec.md`, so it can be passed straight to `read_file`), sorted by string order, joined with `\n`, no trailing newline; `""` when there are none |
| `read_file` | `path` | the file's bytes decoded as UTF-8, undecodable bytes replaced |
| `write_file` | `path`, `content` | `wrote <path>`; writes `content` exactly as given, UTF-8 encoded; makes parent directories |
| `delete_file` | `path` | `deleted <path>` |
| `check_import` | none | `<exit code>\n<output>` of `import <module>` |
| `run_scratch_tests` | none | `<exit code>\n<output>` of pytest over `scratch/` |
| `finish` | `summary` | `finished`; every later call is answered `already finished` as an error |

A call is checked in this order, the first failing check giving its
error result: after a successful `finish`, `already finished`, whatever
the call's name or arguments; an unknown tool name, `bad call: unknown
tool <name>`; an argument whose key is absent or whose value is not a
string, `bad call: missing <argument>`; the `path` rules (Paths), so a
present but empty `path` is `path not allowed: `; then the limits.

`write_file` rejects content over 524288 bytes UTF-8 encoded with
`too large: <path> is <n> bytes, limit 524288`, and a new file that
would make `work/` and `scratch/` together hold more than 200 files
with `too many files: limit 200`.

A path that passes the rules but names nothing, or names a directory
for `read_file` or `delete_file`, or a file for `list_files`, is the
error result `not found: <path>`. Any other `OSError` while running a
tool is the error result `<tool> failed: <message>`.

## Running code

`<python>` is the `interpreter` that the `python` adapter's
`provision(repo_root)` reports (`asset-kinds.md`'s Lookup; the
project's own environment when it commits
`environments/python/requirements.lock`, else `sys.executable`,
`D355`), provisioned once per `generate_agentic` call (a failing
`provision` has already ended generation, as `asset-kinds.md`'s Layout
step says). `check_import` runs `python -c "import <module>"` and
`run_scratch_tests` runs
`python -m pytest -q -p no:cacheprovider --noconftest scratch`.

**In a container** (`D404`). The engine is found as
`specs/architecture/asset-kind-container-policy.md`'s Environment says,
trying in order the names in the module's `CONTAINER_ENGINES`
(`("podman", "docker")`). Before the first model call,
`generate_agentic` makes the **agent image**: the text, each line
ending in `\n`,

```
FROM docker.io/library/python:<major>.<minor>-slim
RUN pip install --no-cache-dir pytest==<version>
```

`<major>.<minor>` and `<version>` printed by `<python> -I -c` for
`sys.version_info` and `pytest.__version__`, followed, when the project
commits `environments/python/requirements.lock`, by the lines
`COPY requirements.lock /tmp/requirements.lock` and
`RUN pip install --no-cache-dir -r /tmp/requirements.lock`. Its tag is
`localhost/hotdocs-agent:<the first 12 hex digits of the SHA-256 of that
text followed by the lock's bytes>`; when `<engine> image inspect <tag>`
fails it is built with `<engine> build --tag <tag> --file
<dir>/Containerfile <dir>`, `<dir>` a temporary directory holding the
text as `Containerfile` and the lock. A failed build ends generation
before any model call with the category `environment` and the message
`agentic sandbox: image build failed: <last non-empty output line>`.
Each command then runs with the container-policy definition's run
command: the policy `sandbox/policy.txt` beside the module (this
component's declared asset), the directories `bundle` (read-only),
`work`, `scratch` and `tmp`, in that order, `--env=PYTHONPATH=/sandbox/work` and
`--env=PYTHONDONTWRITEBYTECODE=1`, the agent image and the command.
The engine's own commands (`info`, `image inspect`, `build`, `run`,
`rm`) run with `generate_agentic`'s environment, which `podman` needs to
reach its machine; `<root>`, from `tempfile.mkdtemp`, is on a path the
engine shares with its virtual machine on macOS (`/var/folders`).
Nothing else from the host is mounted or passed, so the repository,
the home directory and every credential are absent from the container.
After 60 seconds of wall time the container is removed and the result is
`timeout\n<output so far>`.

**Isolation** is the engine's kind, `podman` or `docker`. With no
engine usable, the two tools are answered `no container engine
available: code is not run` as an error and isolation is `none`, no
image is made, unless the caller passed `allow_unisolated_exec=True`:
then each command runs on the host as `<python> ...` with current
directory `<root>` and exactly the environment `PATH=/usr/bin:/bin`,
`HOME` and `TMPDIR` `<root>/tmp`, `PYTHONPATH` `<root>/work`,
`PYTHONDONTWRITEBYTECODE=1`, the child setting `RLIMIT_CPU` to 60
seconds and `RLIMIT_NOFILE` to 256 before exec, the same 60-second wall
time, and isolation `unisolated`. Each such command is started with
`run-environment`'s `containment()` prefix (that module loaded by path
from the tool root's `gen/run-environment/run_environment.py`), decided once per
`generate_agentic` call, and with `HOTDOCS_CONTAINED=1` added to that
environment (`specs/architecture/run-environment.md`, "Containing a
run", `D459`). When `contained` is false, a command is not run while
any `.py` file under `<root>/work` has an `unsafe_signals` finding: the
tool answers `not run while test runs are not contained: <first
finding>` as an error.
