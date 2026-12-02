# Backlog

Ideas and known gaps raised during design discussion but **not yet
decided** — distinct from `notes/initial-ideas.md` (the historical
brainstorm behind decisions already made) and `specs/decisions/` (ratified
ADRs). An entry here moves to a real `specs/decisions/D<N>.md` once
someone actually works through it; until then this is just the list of
things worth coming back to, so they don't get lost or silently dropped.
Once an entry is decided, the decision record holds its rationale and the
entry is removed here.

Nothing here is normative. Nothing here is implemented.

---

## `corpus-graph-builder`'s size status measures one dimension

`SPEC_GUIDELINES.md` §4 names eight sizing dimensions. `component_size`
(`D13`) measures `component_doc_words`, and `corpus-graph-builder`'s
`size_status` (`D200`) is defined on that one alone; `fan_out`/`fan_in`
are cheap graph properties `nodes`/`edges` already expose. But
`generated_code_loc`, `requirement_count`, `acceptance_count`,
`interface_surface` and `guarantee_count` have no named view, and
`spec-linter` writes no persistent, machine-readable findings artifact
(`hotdocs lint` only prints to stdout) for `corpus-graph-builder` to read
instead of recomputing. Adding a dimension means naming its view first,
the way `component_size` was settled, never re-deriving it per caller
(`SPEC_GUIDELINES.md` §10).

## From the authoring and agentic hardening round (2026-11)

- **`llm-endpoint` ignores `stop_reason`.** A single-shot reply cut off at
  `max_tokens` is now caught by the generator's END REPLY sentinel
  (`D304`), but `llm-endpoint` itself should report a `max_tokens` /
  `length` stop as its own error for every caller.
- **`llm-endpoint` forwards `temperature`.** Current Claude models reject
  sampling parameters with a 400; drop it for those models.
- **Tool use for `gemini` and `ollama`.** `llm-tool-endpoint` raises
  `ToolUseUnsupported` for both (`D308`).
- **`bwrap` is specified but untested.** The Linux OS sandbox for agentic
  mode (`specs/architecture/agent-sandbox.md`) has not run on Linux.
- **A tool-loop call log.** `llm-tool-endpoint` writes no
  `.hotdocs/calls/` records; `llm-endpoint`'s single-shot log does.
- **A whole-result grammar step.** `Then the result is <literal>` for
  `criterion-compiler`, so more criteria (the slugify example's among
  them) can be `compiled` rather than `generated-test`; deferred from
  this round (planned as `D306`).
- **Data-type references cascade widely.** `R-ASSEMBLE-013` pulls any
  data type an interface names, even in prose, into dependents' bundles;
  `ModelResponse.md`'s one mention of `GenerationResult` makes that
  schema reach 19 components. Consider resolving only types named in
  signatures or schema blocks.
- **`test-probe` passes a test that fails before the stub.** A test
  whose own setup raises, such as a `KeyError` from `str.format` over a
  template holding braces, reaches no code under test, yet
  `R-PROBE-005` gives it no finding. Such a failure, when no test in the
  file reached the stub, should be a `test_bug`. `D316`'s prompt rule
  covers the one case seen so far.

---

## A test's helpers named `test*` are collected by pytest

`D326` tells `verifier-orchestrator`'s test authors, through
`specs/architecture/verifier-fixtures.md`, never to name a helper with a
`test` prefix. The rule holds for every generated test and belongs in
`test-author`'s fixed prompt text (`D316`), or in its static checks
(`R-AUTHOR-020`) as a top-level `test*` function with parameters that
no fixture supplies. Either change regenerates `test-author` and its
dependents.

---

## The bootstrap dependency-surface gate misreads local names

`tools/bootstrap_component.py`'s dependency surface gate reported
"spec-bundle-assembler has no append" for a candidate whose local list
`assembler` called `.append`: it matches attribute uses by a name's
resemblance to a dependency, not by what the name is bound to. The
port into `surface-checker` (planned on `refine-authoring-agentic`)
should resolve names to the imports they come from.

---

## From the first walk through an installed package (2026-11-23)

Found by installing the `0.1.0` wheel and following `QUICKSTART.md` as a
new user would. `D359` and `D360` fixed the crash on a surface failure,
the version literal and the missing guides; `D361` made `hotdocs spec
check` report a declared asset with no interface file and stopped its
model layer asking which test framework to use. `D363`–`D366` gave
every verb a `--help`, added `hotdocs capability new`, put `/dist/` in
a new project's `.gitignore`, and made the two page builders name
`hotdocs corpus-graph build` when the graph is missing. `D367` put the
documents the guides cite into the package, and `D368` made `hotdocs
verify` say why a capability is not passing. `D369` (issue #21) made an
undeclared `asset_runner` path a test bug the probe catches. These remain.

- **`hotdocs lint` does not look for a declared asset's interface
  file.** `interface/assets/<file name>.md` is required
  (`specs/architecture/asset-kinds.md`). `hotdocs spec check` reports a
  missing one (`D361`); a developer who skips it still learns only from
  `surface-checker`, after a generation. A lint rule beside `R-LINT-034`
  would catch it on every path; `spec-linter` is at the root of the hash
  tree, so it belongs in the next full wave.
- **A surface failure the spec causes is retried.** `generation-loop`
  retries every `surface_failed` attempt (`D310`), but a missing interface
  file, or an export the interface lists under a name the code may not
  use, fails the same way each time. `asset_error` findings whose cause
  is in the spec should end the loop like an environment failure.
  A surface report with an `environment` finding (`R-SURF-006`: the
  Python environment could not be provisioned) is retried the same way;
  `R-LOOP-004` ends the loop at once only for an environment failure in
  generation or verification. Both need the loop to read each finding's
  `kind`, which its interface does not yet allow, so every
  `generation-loop` test is re-authored.
- **A component's own `main` still answers `--help` with a usage
  error.** `hotdocs-cli` turns that answer into the verb's help (`D363`),
  so `hotdocs <verb> --help` works; `compile-criteria` alone answers
  `--help` itself. `specs/architecture/cli-conventions.md` should state
  that `--help` and `-h` print the usage line on stdout with exit code
  0; every CLI component implements that document (26 regenerations),
  so the change waits for a full wave.
- **`asset_runner` could accept `gen/<slug>/<path>`.** Test authors
  reach for the repository path of a declared asset (issue #21). `D369`
  makes that a `test_bug` the probe catches and the author repairs;
  accepting it as the same asset changes the fixture contract in
  `specs/architecture/asset-kinds.md`, which twelve components
  implement, so it waits for a full wave.
- **The drift check reads an example call in `cli.md` as a signature.**
  The `verifier-orchestrator` regenerated for `D369` takes the first
  `main(...)` in `interface/cli.md` as `main`'s parameter list, so an
  example call such as `main(["build"])` drifts against `main(argv)`.
  `R-VERIFY-004` does not say how `cli.md` documents a callable; it
  should say that `cli.md` documents only that `main` exists, and
  `library.md` its signature. `corpus-graph-builder`'s `cli.md` was the
  one such example and was reworded.
- **A faulty capability-scenario test is never re-authored.** `D370`
  makes a scenario reuse its committed test, but nothing attributes a
  failing scenario to its test, so a test with a logic bug fails until
  someone deletes it. A rule like `R-LOOP-007`'s does not fit: scenarios
  run once per `hotdocs verify`, with no retry loop. Options: a
  `hotdocs verify --reauthor=<CS-id>` flag, or re-authoring a scenario
  test once when its capability's realizing code changed and it failed
  the same way before and after.
- **Smaller.** Generated test files end without a newline.
  `hotdocs verify --no-model` describes a component never generated as
  needing a fresh run with a model, when it needs `hotdocs generate`.

---

## Resolved entries

Removed from this file, with their rationale in the decision named:
the subagent-based model-call simulation (`D33`); a `context` property
for component structure (`D21`, `D22`); `GoldenScenarioReport.rationale`
(`D23`); the scanners' webhook failure path (`D26`); `failure_detail` on
compiled criteria (`D27`); `redundancy_flags`' shape (`D28`); the
`graph-query-engine` views and the lint rules built on them (`D13`); a
generating model guessing a dependency's import path (`D46` fixed the
layout rule to a flat module or top-level package, and `D199` plus each
component's `interface/library.md` now state the layout outright).

## From the sql / data-schema / container-policy round (D404-D408)

- `specs/architecture/asset-kinds.md`: the built-in kinds table lists only
  `python` and `javascript`, and "Proposed next" still names
  `sandbox-profile`; add `css`, `sql`, `data-schema`, `container-policy`
  and `prompt` (D407) with the next change to that document (14
  implementers regenerate).
- `sql` strength: `AND` in `BETWEEN x AND y`, `==`, and integer literals
  inside `EXISTS (SELECT 1 ...)` give mutants that never parse or never
  differ; `JOIN`->`LEFT JOIN` is often equivalent under `coalesce(sum(...))`.
  Skip those sites. Five such survivors are unkillable in
  graph-query-engine's `views.sql`.
- `sql` extensions in the mutation sandbox: `asset_runner` finds
  `environments/sql/extensions.txt` above the asset, which in the
  sandbox is the sandbox's own `gen/`; run-environment should pass
  `repo_root` per asset, as it does for drivers.
- `data-schema`: validate a shape at run time where a component reads it
  (D406 consequence); provision key sets differ between adapters
  (`interpreter` present in kind-sql/kind-container-policy, absent in
  kind-css/kind-javascript/kind-data-schema).
- `container-policy`: real-engine criteria assume podman; Docker Desktop's
  probe values are unchecked.
- Changing a dependency's interface regenerates its direct dependents even
  when the added text (a new asset interface file) cannot affect them; a
  `D379`-style re-verify-first path for interface-only misses would have
  saved 13 regenerations in this round.
