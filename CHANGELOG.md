# Changelog

All notable changes to hotdocs are listed here. hotdocs follows
[PEP 440](https://peps.python.org/pep-0440/) versions. Between releases,
`main` carries the next version with a `.devN` suffix, so a build from a
checkout never reports the same version as a published release (#78).

## 0.1.0a8 (unreleased)

### Security
- Test code that hotdocs runs could stop any process you own. Generated
  tests, and above all mutants of code that stops processes, run with
  your rights, and one such run ended every application open on the
  machine at once. Every test run hotdocs starts (criteria, capability
  scenarios, mutation runs, test-probe's stub runs, and agentic runs of
  model code on the host) now runs in a box where it can signal only its
  own processes: `sandbox-exec` on macOS, and `unshare` or `bwrap` on
  Linux. Mutation runs on macOS also can't write outside their own
  folder. Where no box is available, `hotdocs` says so on every run,
  runs mutants one at a time, makes no mutant inside code that sends
  signals, and doesn't run a test or code that signals PID 0, -1 or a
  negative PID. On Ubuntu 24.04 and other systems that block
  unprivileged user namespaces, installing bubblewrap (`bwrap`) may
  allow the box. If you run hotdocs inside a box of your own, set
  `HOTDOCS_CONTAINED=1` (D459).

### Changed
- Mutation scoring is several times faster with the same score: each
  mutant stops at its first failing test, the tests that run the mutated
  line go first, fastest first, and mutants run on two jobs at once (set
  `HOTDOCS_MUTATION_JOBS`, or `mutation_jobs: 1` in a component's
  frontmatter when its tests share a database or a port). A test running
  past 10 times its own unmutated time (at least 2 seconds) counts as a
  hang, and a mutant that times out while the machine is loaded is run
  once more, alone, before it counts as killed (D457).
- The mutation sandbox is now a copy of the repo (the files
  `git ls-files -co --exclude-standard` lists), not just `gen/`, so code
  that reads repo files works there as it does in verification. A mutant
  that writes or deletes files changes only the copy, which is restored
  before the next mutant. Each run has its own temporary folder, removed
  after it (D458).

### Fixed
- A test that fails only in the mutation sandbox is reported with the
  last lines of its output, and a failed mutation baseline with the last
  40. A baseline ended by a signal is retried once alone (D458).
- `hotdocs generate` regenerates a component whose `depends_on` changed
  rather than re-verifying its old code, which no test would catch. The
  provenance record now holds `depends_on`. For an older record it is
  compared with `component.md` as committed with the record, and when
  that is not possible (no git, a manifest not yet committed, or a
  shallow clone missing the commit) the result says
  `note: couldn't compare depends_on: <why>` (D454, #105).
- An exception raised while hotdocs handles one acceptance criterion no
  longer ends `hotdocs verify`. That criterion fails with origin
  `environment`, naming its acceptance file, the exception's type and its
  message, and every other criterion and component is still checked
  (D456, #112).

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
