---
id: arch-run-environment
title: Run Environment
status: draft
owners: [pipeline-team]
depends_on: [arch-asset-kinds, arch-test-drivers]
---

# Run Environment

## Purpose

How every pytest run of a component's or capability's tests, criterion,
baseline or mutant, reaches its declared assets and test drivers
(`specs/architecture/asset-kinds.md`, `specs/architecture/test-drivers.md`,
`D383`). `comp-run-environment` provisions them once per verification and
writes the plugin; its callers add the plugin to each run.

## The plugin

Each `prepare` call writes a fresh temporary directory `<plug>` holding
only `hotdocs_run_plugins.py` and, for a component with shared fixtures
(`specs/architecture/test-reuse.md`), the package
`<plug>/hotdocs_fixtures/`: an empty `__init__.py` and a copy of each
fixture file (`D452`). A shared fixture is each `*.py` file directly in
`specs/components/<slug>/acceptance/fixtures/`, imported by a test as
`hotdocs_fixtures.<file name without .py>`. `prepare` imports each
once, `<interpreter> -B` with `<plug>` alone on `PYTHONPATH`; when one
raises it returns `ok` false with `failure_message`
`fixture <path> failed to import: <type(exc).__name__>: <str(exc)>`,
`<path>` the file's repo-relative path with `/`, such as
`specs/components/qux/acceptance/fixtures/broken.py`. Every run that uses it gets
`-p hotdocs_run_plugins`, `<plug>` as the last `PYTHONPATH` entry, and
the environment variables `HOTDOCS_ASSETS` and `HOTDOCS_DRIVERS`, each a
JSON list:

- `HOTDOCS_ASSETS`: one object per declared asset, in declaration order,
  `{"path": <declared path>, "file": <absolute path of that asset in the code being verified>, "adapter": <absolute path of the kind's adapter module>}`,
  `[]` when none. The code being verified is `gen/<slug>/` for a
  criterion run and the mutation sandbox's copy for a mutation run.
- `HOTDOCS_DRIVERS`: one object per declared driver, sorted by name,
  `{"name": <name>, "fixture": <the adapter's FIXTURE>, "adapter": <absolute path of the driver's adapter module>, "repo_root": <absolute repo_root>}`,
  `[]` when none.

The plugin imports nothing from `hotdocs` and defines:

- the function-scoped fixture `asset_runner`, a function of one `path`.
  It reads `HOTDOCS_ASSETS` when the fixture is requested; for the entry
  whose `path` equals it, it loads the module at `adapter` with
  `importlib.util.spec_from_file_location` and returns
  `module.asset_runner(Path(file))`; any other `path` raises `KeyError`
  with the message
  `asset_runner: <repr of path> is not a declared asset (declared: <each entry's path, joined by ", ", or none>)`
  (`D369`).
- for each `HOTDOCS_DRIVERS` entry, read when the plugin is imported, a
  function-scoped fixture named its `fixture`, taking pytest's
  `tmp_path`: it loads the module at `adapter` the same way, yields
  `module.open_session(Path(repo_root), tmp_path)`, and calls the
  session's `close()` at teardown, also when the test failed.

A test using a fixture of a driver not declared errors at setup, as for
any unknown fixture.

## Timeouts

Every run's timeout kills "the whole process tree": that is every process descended
from the run, found by walking parent links (`ps -eo pid=,ppid=` or the
platform's equivalent) when the timeout fires and killed before the run
itself. Killing the run's process group is not enough: a descendant
that started its own session, as a nested verification does, leaves
the group and outlives the run, busy, with no parent.

## Ending a run

Parent links miss a process whose parent has already exited: it is
re-parented to process 1 and is no longer anyone's descendant. A
mutant of code that kills processes can leave exactly such a process,
which then runs for hours (issue #66, `D428`). So every run is also
marked, and cleaned up by its mark:

- Each run gets a fresh token, 32 lowercase hex digits from
  `secrets.token_hex(16)`, and its environment's `HOTDOCS_RUNS` is the
  inherited `HOTDOCS_RUNS` with `:<token>` appended (just `<token>` when
  none is inherited). A nested run so keeps every outer run's token.
- When the run ends, by exiting or by its timeout, after the process
  tree is killed, every process of the current user still running whose
  environment's `HOTDOCS_RUNS`, split on `:`, holds the token is killed
  with `SIGKILL`. Environments are read with `ps -E -o pid=,command=`
  on macOS and from `/proc/<pid>/environ` on Linux; a process whose
  environment cannot be read is skipped. The run's own process and this
  process are never killed.


## Containing a run

Test code runs with the user's own rights, so without a box it can
signal any process the user owns: `kill(-1, SIGKILL)` ends every one
(`D459`). Every test run hotdocs starts is therefore started inside a
box that lets it signal only its own processes, when the system has
one. `run-environment`'s `containment()` decides, afresh on each call,
by the first that applies:

1. `HOTDOCS_CONTAINED` is `1` in the environment: the caller already
   contains this process (sandboxes do not nest). No prefix; `note`
   `contained by the caller`.
2. On macOS, `sandbox-exec` is found with `shutil.which` and
   `sandbox-exec -p <profile> /usr/bin/true` exits 0 within 10 seconds:
   the prefix is `["sandbox-exec", "-p", <profile>]`, `note`
   `contained by sandbox-exec`, `<profile>` exactly
   `(version 1)(allow default)(deny signal)(allow signal (target same-sandbox))(allow process-exec (with no-sandbox) (literal "/bin/ps"))`.
   `/bin/ps` is setuid, and `sandbox-exec` refuses to start a setuid
   program inside a box, so it is the one program started outside it;
   it only lists processes, and every signal stays refused.
3. On Linux, `unshare` is found and
   `unshare --user --map-current-user --pid --fork --mount --mount-proc /bin/true`
   exits 0 within 10 seconds: that prefix without `/bin/true`, `note`
   `contained by unshare`. The run keeps the real user id and its own
   `/proc`, so it sees and can signal only its own processes.
4. On Linux, else `bwrap` is found and
   `bwrap --unshare-pid --die-with-parent --dev-bind / / --proc /proc /bin/true`
   exits 0 within 10 seconds: that prefix without `/bin/true`, `note`
   `contained by bwrap`.
5. Otherwise no prefix, `contained` false, and `note`
   `not contained: <why>`, `<why>` naming each tool tried, in order,
   as `<tool> not found` or `<tool> refused: <first line of its output>`
   (its stderr then its stdout, the first line stripped of surrounding
   space), joined by `; `; on Linux without `bwrap` it ends
   `; installing bubblewrap (bwrap) may allow containment`. Each call
   that finds the run not contained writes exactly one line to
   `sys.stderr`, `hotdocs: warning: test runs are <note>`; a call that
   finds it contained writes nothing. Callers call it once per `verify`
   or `score`, so a run warns once.

`sandbox-exec` is tried only on macOS (`sys.platform` `darwin`), and
`unshare` then `bwrap` only on Linux; each is found with `shutil.which`
against `PATH` at call time, and a prefix starts with the path
`shutil.which` returned, followed by the arguments above, the command
following unchanged.

Every run of test code (a criterion, a scenario, a mutation baseline,
faulty-test, coverage or mutant run, a `test-probe` stub run, and an
agentic run of model code on the host) is started as the prefix followed
by its own command, with `HOTDOCS_CONTAINED=1` in its environment, so a
hotdocs run inside it never tries a second box.

**A session of its own.** Every such run is also started with
`start_new_session=True`, so its process group is its own and
`os.kill(0, ...)` or `os.killpg` of its own group reaches only the run,
with or without a box (`D463`). The run's cleanup (`kill_tree`, then
`end_marked` for a marked run; for a container run, removing the
container, then stopping the engine's client) runs in a `finally`
around the wait, so an exception in hotdocs, `KeyboardInterrupt`
included, ends the run and its descendants before it propagates. The
run does not get the terminal's Ctrl+C; hotdocs does, and ends the run
that way.

**Writes, for mutation runs on macOS only.** When the prefix is
`sandbox-exec`'s, every mutation run's profile (baseline, faulty-test,
coverage and mutant runs alike, `D464`) is the one above followed by
`(deny file-write*)(allow file-write* (subpath "<sandbox>") (literal "/dev/null") (literal "/dev/tty") (literal "/dev/dtracehelper") (regex #"^/dev/fd/") (regex #"^/dev/ttys"))`,
`<sandbox>` the job's `<tmp>` with symbolic links resolved
(`os.path.realpath`), which holds the run's own `TMPDIR`. A mutant that
reaches an absolute path or `~` then writes nothing there, and a test
that writes there fails the baseline and is faulty, never a kill.

## When a run is not contained

When `contained` is false, nothing fails because of it, and three things
keep the danger out instead:

- **Literal signals are not run.** Before a run, each Python file of the
  code being verified and the test file are read with `unsafe_signals`:
  a call of `os.kill`, `os.killpg` or `signal.pthread_kill`, by
  attribute or by a name imported from `os` or `signal`, whose first
  argument is an integer constant of 0 or less, or a unary minus of any
  expression, is one finding `<path>:<line>: signals PID <source of the
  argument>`, `<path>` being `str()` of the path as given and the source
  as `ast.unparse` writes it, such as `/w/qux.py:4: signals PID -1`.
  The files read are, in this order, each `.py` file of the code being
  verified, then the test file, every one as a resolved absolute path
  (`Path.resolve()`), the code files sorted: for a scenario, the code of
  every realizing component. A run with findings is not started: its criterion,
  scenario or stub run fails with `failure_origin` `"environment"` and
  the message `not run while test runs are not contained: <first finding>; a test that must signal such a PID needs a box (sandbox-exec, unshare or bwrap), or must hold the call only as text it never runs`, which says how such a test can still be
  written; below, that message is "the refusal".
- **No mutant can signal.** `mutation-scorer` makes no mutant on a line
  inside a function that sends signals: one whose body calls `os.kill`,
  `os.killpg`, `signal.pthread_kill`, a method named `kill`, `terminate`
  or `send_signal`, a `subprocess` function or `Popen` whose first
  argument is a list or tuple whose first element is the string `kill`
  or `pkill`, or a function of the same module that sends signals.
  `signalling_lines(path)` gives those lines. Each such site is counted
  in `signal_sites_skipped`, and is neither killed nor a survivor.
- **One job.** Mutants run one at a time.

Mutants also run one at a time when the caller contains the run (`tool`
null, `contained by the caller`): every job then shares the caller's
box, and a mutant in one job could still stop another job's run and
turn its survivor into a kill. Parallel jobs need a box per run.

**Stand-in tools, for tests.** A test of a component that starts runs
checks containment without a real box, and never stands in for
`run-environment` itself: it makes a directory `bin` with an executable
`bin/sandbox-exec` script (`#!/bin/sh`) that appends one line to
`bin/sandbox-exec.log`, `cwd=` and the output of `pwd -P`, a tab, then its
arguments joined by spaces, then exits 0 when its last argument is
`/usr/bin/true`, and otherwise drops its first two arguments (`-p` and
the profile) and runs the rest with `exec "$@"`. A line that is not the
probe so ends with the run's own command.
With pytest's `monkeypatch` it puts `bin` first on `PATH`, deletes
`HOTDOCS_CONTAINED` and sets `sys.platform` to `"darwin"`. For "not
contained" it instead sets `PATH` to an empty directory followed by the
directory of the interpreter, deletes `HOTDOCS_CONTAINED` and sets
`sys.platform` to `"darwin"`, so no tool is found. hotdocs starts
`git` and `ps` by their absolute paths (`/usr/bin/git` when `git` is not
on `PATH`, `/bin/ps`), and when one cannot be started, `repo_root` is
not a git work tree, or the run's cleanup kills nothing, without
raising.
