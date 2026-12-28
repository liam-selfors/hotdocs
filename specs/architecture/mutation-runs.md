---
id: arch-mutation-runs
title: Mutation Runs
status: draft
owners: [pipeline-team]
depends_on: []
---

# Mutation Runs

## Purpose

How `mutation-scorer` runs a component's generated tests against
mutants (`R-MUT-001`, `D383`), so that a mutant's run sees
the same layout as the criterion run and a score is only ever computed
from tests that pass on the unmutated code (`D324`).

## Rules

**The tests.** Mutation runs use the `generated-test` files of the
criteria whose `result` is `pass`, and no other file: `verifier-orchestrator`
passes exactly those. With no such file, no baseline or mutant runs.

**The sandbox.** A fresh temporary directory `<tmp>` holds a copy of
the repo (`D458`), never a link into it, so a mutant that writes or
deletes acts only on the copy:

- In a git work tree, every path `git ls-files -co --exclude-standard -z`
  lists when run at `repo_root` (tracked files, and untracked ones that
  are not ignored) is copied to the same relative path under `<tmp>`;
  a symbolic link is copied as a link with the same target, and a listed
  path that no longer exists is skipped.
- Otherwise, every file under `repo_root` is copied, except under a
  directory named `.git`, `.hotdocs`, `.venv`, `node_modules` or
  `__pycache__`. When their sizes add up to more than 500 MB, nothing is
  copied or run, `mutation_score` is `null` and `mutation_error` is
  exactly `sandbox copy over 500 MB outside git: <n> MB`, `<n>` the total
  in whole MB rounded down.
- In both cases `<tmp>/gen/<slug>/` is then a copy of
  `<repo_root>/gen/<slug>/` without `__pycache__`, even where git lists
  none of it.

The copy is made once for each job (below), never per mutant. Only
`<tmp>/gen/<slug>/` is mutated. Each run's working directory is
`<tmp>/gen/<slug>`, its `PYTHONPATH` that directory then the plugin
directory (below), with pytest's `--noconftest`. Code that finds the repo
root or its dependencies from its own `__file__` (the parent of the
nearest `gen` directory) reaches the same files in the sandbox as in the
criterion run.

**Restoring the copy.** After the copy is made, a snapshot records each
file's path, size and modification time in nanoseconds (`os.lstat`, not
following links), outside `__pycache__`. After every run (the
baseline, each faulty-test run, the coverage run, and each run of a
mutant), every file whose size or time differs from the snapshot, or
that is missing, is written back from the original bytes, and every file
or directory not in the snapshot, outside `__pycache__`, is removed, so
every run starts on the copy as the snapshot recorded it and one run's
damage never reaches the next.

**A mutant is in place for each of its runs** (`D461`). The restore
after a mutant's run puts the original file back, so before each of
its runs, its lone rerun's included, the mutant is applied again with
its adapter's `apply_site`. Right before each such run, the file the
site names (a Python site's `<relative path>`, an asset site's asset
file) is compared with the bytes the mutant's first application left
there. When they differ, or equal the original file, no further run
starts, `mutation_score` is `null`, and `mutation_error` is exactly

    mutant not in place before a run: <description>

with `<description>` the site's `description`.

**Language outside an asset.** Whenever a baseline would run, before
it, every `.py` file of
the copy, outside `__pycache__`, in order of relative path compared as
`/`-joined strings, is parsed and its `str` constants are
read in `ast.walk` order, including each part of an f-string and never
a docstring (the first statement of a module, class or function body).
The first constant at least 200 characters long that matches
`\bfunction\s*[\w$]*\s*\(|=>|\b(const|let)\s` and contains `;` or `{`
holds JavaScript no mutant reaches: no baseline or mutant runs,
`mutation_score` is `null`, and `mutation_error`
is exactly

    javascript in a string at <file>:<line>; declare it as an asset (specs/architecture/asset-kinds.md)

with `<file>` the file's path relative to `<tmp>/gen/<slug>/`, using
`/`, and `<line>` the constant's `lineno` (issue #13, `D343`).

**The baseline.** Before any mutant, and even when there is none, the
tests run once on the unmutated copy, with the 300-second timeout. If that run passes, each
mutant's time limit is 2 seconds or 10 times the baseline's own run time,
whichever is larger. A run that ends from a signal (a negative exit
status) is run once more by itself before anything else is decided
(`D458`). If it then exits nonzero or times out, no mutant runs
(but see "Faulty tests"): `mutation_score` is `null`, and
`mutation_error` is exactly one of

    mutation baseline failed in the sandbox: pytest exited <code>
    mutation baseline killed in the sandbox by signal <n>
    mutation baseline timed out in the sandbox after 300 seconds

with `<code>` pytest's exit status and `<n>` the signal's number, each
followed by a newline and the last 40 lines of that run's output
(stdout and stderr together), when it printed any. `mutation_error` is `null` in every case
this document does not name.

**The plugin.** Every baseline and mutant run gets the plugin
`specs/architecture/run-environment.md` describes, its asset files
those of the copy, `<tmp>/gen/<slug>/<path>`.

**The sites.** Each site gives exactly one mutant, applied alone to the
copy, in this order:

- *Python* (`D159`, `D172`, `D344`): the sites the `python` adapter,
  `comp-kind-python` found by asset-kinds.md's Lookup, lists with
  `strength_sites(<tmp>/gen/<slug>)`, in that order; each mutant is
  `apply_site(<tmp>/gen/<slug>, site)`. The rules, every `.py` file of
  the copy in order of relative path compared as `/`-joined strings,
  and Python's operator swaps, are
  `specs/architecture/asset-kind-python.md`'s "Strength check", stated
  there exactly as this document stated them before `D344`. A site
  whose `description` line (`<relative path>:<line>:`) lies inside a
  matching copy of a shared block the component does not own is
  dropped before any mutant runs (`specs/architecture/shared-code.md`,
  `D427`); the shared blocks are those of the documents on the
  component's `interface/library.md` `Implements:` line under
  `<repo_root>`.
- *Assets* (`specs/architecture/asset-kinds.md`, `D343`): after every
  Python site come, for each asset the component declares, in
  declaration order, the sites the kind's adapter lists with
  `strength_sites(<tmp>/gen/<slug>/<path>)`, in that order. Each gives
  one mutant: `apply_site(<tmp>/gen/<slug>/<path>, site)`.

**Coverage.** After a passing baseline, the tests run once more on the
unmutated copy with a pytest plugin of the scorer's own (in `<tmp>`,
outside the copy) that records, for each test by its node id, the time
it took and the lines of `.py` files under `<tmp>/gen/<slug>/` executed
while it ran, using `sys.monitoring` where the interpreter has it and
`sys.settrace` otherwise. Lines executed outside any test, such as on
import, count as covered by every test. When this run does not exit 0,
or records no test, no ordering is used: every mutant runs as "The
rest" says for an asset site.

**A mutant's runs** (`D457`). Its time limit counts across all its runs,
each getting what is left. Every run passes `-x`, so pytest stops at the
first failing test.

1. A Python site, whose `description` begins `<relative path>:<line>:`,
   first runs the tests covering that line, fastest first by their
   coverage time, by node id. With none, this step runs nothing.
2. If that run exited 0, the remaining tests run, by node id in the
   order the coverage run met them, against the mutant applied again
   (`D461`): a mutant only a test outside its covering set catches is
   killed.

An asset site, or any site when coverage recorded nothing, runs all the
tests, as the baseline does, with `-x`. A mutant is killed when a run
exits nonzero or its time limit is reached, and survives when every run
exited 0, so the score is that of running every test against it.

**A time limit for each test** (`D457`, `D464`). The coverage run times
each test's body only: the time from the start to the end of its call
phase (`pytest_runtest_call`), fixture setup and teardown excluded.
Every run of a mutant also loads a pytest plugin of the scorer's own
that writes a test's node id and the time to a file when its call
phase starts, and removes that file when the phase ends. While the file
is there, the test may run for 2 seconds or 10 times its coverage time,
whichever is larger; when it runs longer, the run is ended with its
whole process tree and counts as having reached its limit. Setup and
teardown, and a test the coverage run did not time, have only the
mutant's limit.

**A timed-out mutant** (`D457`), one whose run reached a test's limit or
the mutant's, is killed, unless at that moment `os.getloadavg()[0]` was
larger than `os.cpu_count()`, both read at that moment through the
module imported as `import os`. Then it runs once more, alone, after every
other mutant of the component has finished, with the same limits and
the same runs, each with the mutant applied again (`D461`), and is
killed only if that also fails or times out.

**Each run's temporary folder** (`D458`). Every baseline, faulty-test,
coverage and mutant run has `TMPDIR`, `TMP` and `TEMP` set to a fresh,
empty directory made for that run with `tempfile.mkdtemp(dir=<tmp>)`,
outside the copy's snapshot, so no two runs share a path, and that
directory is removed when the run ends, so nothing a run makes
in its temporary folder outlives it or slows the machine's.

**A cap on what a run writes** (`D458`). While a mutant's run goes on,
the scorer counts, about once a second, the entries (files, directories
and links) and their bytes under the job's `<tmp>`, stopping its count
once a cap is passed. The caps are 50,000 entries or 10 times the
entries the baseline run added there, whichever is larger, and 2 GiB or
10 times the bytes it added, whichever is larger, both counted beyond
the copy's snapshot. A run that passes either is ended with its whole
process tree, as a hang: the mutant is killed and is never run again.
Files a test writes by an absolute path outside `<tmp>` are not counted
or contained.

**Removing the sandbox.** Each job's `<tmp>` is made with
`tempfile.mkdtemp()` in the scorer's own process and removed, with
everything in it, before `score` returns, on every path, a
`mutation_error` included. Everything else the scorer makes for its
runs (its coverage and time-limit plugins, the files they write, captured
output) is inside a job's `<tmp>`, so once `score` returns it has left
nothing in its own temporary folder.

**The load** is read in the scorer's own process by calling
`os.getloadavg()` through the module imported as `import os`, at the
moment a run reaches a limit.

**Parallel jobs.** Mutants run on up to `J` jobs at once, `J` being the
environment variable `HOTDOCS_MUTATION_JOBS` read as a positive integer,
else `2`, and `1` whenever the component's `component.md` frontmatter
has `mutation_jobs: 1`, as a component sets it when its tests share
something outside the copy, such as a database server or a fixed port.
Each job has its own `<tmp>` copy, made and snapshotted as above. Mutants
are handed out in site order, the first `J` one to each job in turn and
each later one to the first job to finish, so with at least `J` mutants
every job runs one; results are kept in site order. The
baseline, faulty-test and coverage runs always run alone, in the first
job's copy. Every mutant applies to the job's copy before each of its
runs, and the copy is restored after each.


**An adapter failure.** When a kind's `strength_sites` or `apply_site`
raises, `python`'s included, no further mutant runs, `mutation_score`
is `null`, and `mutation_error` is exactly

    <kind> adapter failed: <ExceptionType>: <message>

with `<ExceptionType>` the exception's class `__name__` and `<message>`
its `str()`.

**The interpreter.** The baseline and every mutant run under the
`RunEnvironment`'s `interpreter`, the one the `python` adapter's
`provision` reported (`D344`), never `sys.executable` unless that is
what it reported.

**The score.** Killed mutants over all mutants, Python and asset alike,
one score for the component (`D124`), `1.0` when there are no mutants;
a mutant is killed when its run exits nonzero or times out.

**Faulty tests.** When the baseline fails, each test file runs alone in
the same sandbox with the same 300-second timeout, a run ending from a
signal running once more first. Each file that fails
alone is a faulty test, its output being the last 20 lines that run
printed: it depends on where it runs, not on the code
(`specs/architecture/test-reuse.md`). It is reported, and the baseline
runs again without it. With no file left, nothing more runs and
`mutation_score` and `mutation_error` are both null. When no file fails
alone, or the second baseline also fails, `mutation_error` is reported
as above. `verifier-orchestrator` fails each faulty test's criterion
with `failure_origin` `"test"` and `failure_detail.message`
`test fails in the mutation sandbox: <its output>` (`D458`), so the test
author sees what failed, and has `test-supply` discard its committed
file.

Test fixtures: a fixture making a component's code load a dependency
by path writes the dependency as `<repo_root>/gen/<dependency-slug>/<module>.py`
and has the component's module load it from
`Path(__file__).resolve().parents[1] / "<dependency-slug>" / "<module>.py"`.
The criterion run's working directory is `repo_root` and the sandbox's
is `<tmp>/gen/<slug>`, so a cached test asserting
`(Path.cwd() / "specs").is_dir()` passes its criterion and fails the
baseline. A test that finds the repo from its own `__file__` instead
sees the same files in both.
