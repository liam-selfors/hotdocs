# Changelog

All notable changes to hotdocs are listed here. hotdocs follows
[PEP 440](https://peps.python.org/pep-0440/) versions. Between releases,
`main` carries the next version with a `.devN` suffix, so a build from a
checkout never reports the same version as a published release (#78).

## 0.1.0a11 (unreleased)

## 0.1.0a10 (2026-12-31)

### Fixed
- Saving the provider choice no longer empties `hotdocs.toml` when the
  write fails partway: the new file takes the old one's place only once
  it is complete (D181).
- The README and QUICKSTART no longer say that every result is scanned
  for licenses: the license scan has no reference code to compare with
  yet, so it reports `not evaluated`.
- The installed package now holds
  `specs/architecture/upstream-projects.md`, which `QUICKSTART.md` cites.
- Closing the terminal or ending hotdocs with SIGTERM could leave a test
  run going, since each run has its own session. SIGTERM and SIGHUP now
  end runs through the same cleanup as Ctrl+C, and hotdocs exits with
  143 or 129. Ctrl+C during mutation scoring now also ends the mutant
  runs at once (D467, #141).
- The mutation scorer no longer passes a run that has already ended to
  `kill_tree` (D466, #140).
- A shared fixture's import check now runs in the same box as every
  other test run, and no process id of 1 or less is ever signalled
  (D469, #130).
- The surface check no longer reads a local variable named like a
  dependency's module (`page_views = tables["page_views"]`) as that
  dependency, which blocked generation with `<dep> has no <name>`. A
  scope that imports the module keeps the name as the dependency, also
  with a fallback such as `zed = None` after `except ImportError` or
  `import zed as z`, and the message now names the file and line (D460,
  #124).

### Changed
- `hotdocs generate --reverify-only` no longer needs a model, so the
  command `hotdocs verify` prints works in a project that sets none. A
  component with a model-judged criterion, or with a test that would have
  to be written again, is reported as `model_needed` with a note to pass
  `--model`, and the others still run (D471).
- When a generated test fails the same way in two attempts, `hotdocs
  generate` now has it written again once, from the spec, before it
  stops, so a build that keeps failing takes three attempts instead of
  two (D470).
- Ready now covers a component's indirect dependencies: when code two or
  more steps down its chain changes, `hotdocs verify` runs its committed
  tests again without a model, and `hotdocs generate` does the same
  before it regenerates anything (D462, #126).
- `hotdocs generate` and `hotdocs verify` now agree on stale tests: a
  change to `testing.md` or a file on its `Uses:` line makes the tests
  written from it stale for both. A stale test is replaced only once its
  new one is written, and generate says which new tests fail before it
  regenerates (D465, #135, #120).
- Tests written by earlier versions stay current after the upgrade. Only
  a component whose `testing.md` or `Uses:` file changed after its tests
  were written now shows as not ready: run `hotdocs generate
  <component-id>` for each one listed. Records made before 0.1.0a10 are
  checked the slow way; `hotdocs generate --reverify-only --all-stale`
  refreshes them without a model call.
- `hotdocs verify` counts a component as ready when its record is up to
  date and only its environment can't be read here, for example with no
  container engine running, and says so in a note. An environment that
  was read and differs is still not ready (D468, #138).

## 0.1.0a9 (2026-12-27)

### Security
- Every test run now starts in its own session, so on Linux it can't
  signal hotdocs or the program that started it (D463).

### Fixed
- In 0.1.0a8, a mutant caught only by a test that doesn't run the
  mutated line directly counted as survived, so mutation scores could
  come out too low. Each run of a mutant now starts with
  the mutant in place, and scoring stops with an error if it isn't
  (D461, #134).
- In 0.1.0a8, a test with slow setup, or on macOS a test that writes
  outside its own folder, could be counted as catching a mutant it
  never saw, so scores could come out too high. Score again with
  0.1.0a9 if your tests have setup that takes a second or more
  (D464, #136).

## 0.1.0a8 (2026-12-26)

### Security
- Fixed a potential risk: test code hotdocs runs could signal other
  processes of the same user (#127). Every test run now runs in a box
  where it can signal only its own processes: `sandbox-exec` on macOS,
  `unshare` or `bwrap` on Linux. Where no box is available, hotdocs warns
  and avoids the risk instead. If you run hotdocs inside a box of your
  own, set `HOTDOCS_CONTAINED=1` (D459).

### Changed
- Mutation scoring is several times faster with the same score: covering
  tests run first and each mutant stops at its first failure, with two
  jobs at once (`HOTDOCS_MUTATION_JOBS`, or `mutation_jobs: 1` for tests
  that share a database or a port) (D457).
- The mutation sandbox is a copy of the repo, restored after every run,
  so code that reads repo files works there as in verification (D458).
- The package lists its project links, so PyPI shows them.

### Fixed
- A test that fails only in the mutation sandbox is reported with the
  end of its output (D458).
- `hotdocs generate` regenerates a component whose `depends_on` changed
  instead of re-verifying its old code (D454, #105).
- An exception while handling one acceptance criterion fails that
  criterion, not the whole `hotdocs verify` (D456, #112).

## 0.1.0a7 (2026-12-23)

### Fixed
- `hotdocs generate --reverify-only` leaves a sealed component whose
  record is current alone, so a run that finds nothing stale changes no
  file (D453).
- `hotdocs verify` no longer stops with a traceback when a test holds a
  string that cannot be parsed as Python, such as a lone surrogate. Such
  a string is simply not a fake module. A regression in 0.1.0a6 (D455).

## 0.1.0a6 (2026-12-23)

### Added
- `hotdocs generate --reverify-only`, with several components or
  `--all-stale`, re-verifies the committed code and never generates: a
  failed re-verification, or a miss such as a changed spec, is reported
  and changes nothing (D451, #101).
- Shared test fixtures: a component's `acceptance/fixtures/*.py` are
  shown to the test author and imported by its tests as
  `hotdocs_fixtures.<name>`, never copied into each test. A fixture that
  fails to import is reported by name as an environment failure, so
  good code is never regenerated because of it. Components without
  fixtures are unchanged (D452, #75).

### Fixed
- `hotdocs verify` reports a component whose dependency's code changed as
  `dependency code differs`, not `hash formula differs` (D450).

## 0.1.0a5 (2026-12-22)

### Changed
- A component's provenance record holds the hash of each of its generated
  files and tests, and `hotdocs verify` misses when they changed
  (`code differs`, `tests differ`) or when the record's two copies
  differ (`records differ`). `hotdocs generate` authors a changed test
  afresh and regenerates changed code. Every record misses once after
  upgrading; `hotdocs generate <component>` re-verifies the committed
  code with no regeneration (D449, #95).

### Fixed
- An environment that cannot be set up, such as a browser that fails to
  launch, is reported as `environment unavailable` with the step that
  failed, instead of as a missing record (D448, #93).

## 0.1.0a4 (2026-12-22)

### Added
- Build on another hotdocs project installed as a package: `[[upstream]]`
  in `hotdocs.toml`, qualified dependencies such as `dmt:comp-model-schema`,
  `hotdocs upstream sync` to write the shims, and staleness, lint and
  impact analysis that follow the upstream's specs and code (D415, #46).
- `hotdocs verify --rerun-on-env-drift`, for CI: a component whose
  environment differs from the one recorded is run again in place and
  nothing is written (D437, #76). A capability runs its committed scenario
  tests again the same way (D443, #86).
- `hotdocs verify --rerun=<P-id>` runs a capability's scenarios again and
  records them even when its record is current, authoring the failed ones'
  tests afresh (D444, #82).
- `[llm]` in `hotdocs.toml` may leave out `model`, and `hotdocs init
  --check` takes `--model` (D441, #85).
- `generate` and `verify-component` say what drifted from the documented
  interface, and `generate`'s next attempt is told (D445, #83).

### Changed
- A component's acceptance criteria are part of its spec hash, so a
  criterion edit makes it stale and `generate` re-verifies it with
  freshly authored tests. Every manifest misses once after upgrading;
  `hotdocs generate <component>` re-verifies the committed code with no
  model call (D436, #74).
- `generate --reauthor` re-verifies a component whose provenance is
  current, instead of reporting a hit (D436, #74).
- A capability's record holds its environment apart from its content hash,
  and a miss has a reason. Every capability record misses once after
  upgrading; `hotdocs verify --model=<model>` runs the scenarios again
  (D443, #86).

### Fixed
- `--model` with no value uses the model of `hotdocs.toml` instead of
  taking the next option as the model id, and a capability record made
  with such an id is run again (D442, D444, #80, #82).
- The schema of `hotdocs.toml` accepts `[[upstream]]` (D415).

## 0.1.0a3 (2026-12-20)

### Added
- `sql`, `data-schema` and `container-policy` asset kinds, and agentic
  mode in a container (D404-D409).
- Portable Python provenance: reachable packages recorded by name, exact
  pins in locks, and `environment differs` names what drifted
  (D410-D412).
- Design for building on another hotdocs project installed as a package
  (D415, #46), implemented in 0.1.0a4.
- CI on every pull request: `hotdocs lint` and a no-model release check
  of the built wheel (`tools/release_check.py --no-model`).

### Changed
- Spec budget, verifier split, browser drivers and visual style
  (D373-D388).
- Re-verify instead of regenerate when only the hash formula, gate
  versions, or a kind or driver adapter changed (D394, D395).
- Screenshot judgments; a browser test's author receives the fixture's
  API; a test that misuses its driver's API is blamed on the test
  (D396-D401).
- Capability scenarios get their drivers' guidance, and a skipped run
  is not a pass (D402, D403).
- The graph views read frontmatter with PyYAML instead of DuckDB's yaml
  extension (D414).
- Spec check, generate outcomes, shared code, secret scan and lint
  scope, mutation and retry fixes (D416-D435).

### Fixed
- Every standard build of a checkout packs the tool root, so
  `pip install .` and `pip install git+…` give a working `hotdocs`
  (D413, #47).
- Lint, spec check and test-author crash fixes (D389).
- A build from `main` no longer reports the published 0.1.0a2's version
  (#78).
- Releases are built, tagged and published by CI when a release version
  lands on `main`, so the published wheel is the tagged commit's build.

## 0.1.0a2 (2026-11-27)

Published on PyPI and in the Homebrew tap.

## 0.1.0a1 (2026-11-23)

First alpha on PyPI.
