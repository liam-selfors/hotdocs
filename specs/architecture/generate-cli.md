---
id: arch-generate-cli
title: The hotdocs generate Command Line
status: draft
owners: [pipeline-team]
depends_on: []
---

# The `hotdocs generate` Command Line

`component-gate-runner`'s `main` (`D370` moved this text here from its
`interface/cli.md`).

```
hotdocs generate <component-id> --model=<model-id> [--seed=<n>] \
  [--retry-feedback=<R-id>,...] [--reauthor=<AC-id>,...] [--max-attempts=<n>] [--mode=single|agentic] \
  [--allow-unisolated-exec] [--allow-gaps] [--repo-root=<dir>] [--format=json|text]
```

The one command a developer uses to (re)generate a component
(`D91`/`D93`), one component per call.

`main(argv)` receives `argv` beginning `["generate", <component-id>,
...]`. Every flag takes its value either as `--flag=value` or as the
next argument.

- `<component-id>` — `comp-<slug>`; it must have a
  `specs/components/<slug>/component.md` under `--repo-root`.
- `--model` — required, no default (`R-GATE-002`).
- `--seed` — integer, default `0`.
- `--retry-feedback` — comma-separated `R-id`s, passed to
  `run_component_gates` as a list; omitted means `None`.
- `--reauthor` — comma-separated criterion ids whose tests are authored
  afresh (`R-GATE-012`); omitted means `None`. A component whose
  provenance hits is then re-verified, not reported as a hit (`D436`).
- `--max-attempts` — integer, at least `1`, default `3` (`R-GATE-010`).
- `--mode` — `single` (default) or `agentic` (`R-GATE-010`).
- `--allow-unisolated-exec` — takes no value; lets agentic mode run the
  model's code with no OS sandbox.
- `--allow-gaps` — takes no value; generates even when `spec check`'s
  kept verdicts record a contradiction for one of the component's
  criteria as they now read (`R-GATE-014`, `D430`).
- `--repo-root` — default the current directory.
- `--format` — `json` prints the `ComponentPipelineResult` as JSON,
  converted as `specs/architecture/json-values.md` gives (`D318`), on
  one line (`D440`);
  `text` (default) prints, as its first line (`D440`),
  `<component-id>: <status>`, where `<status>` is `provenance hit`,
  `reverified` (`R-GATE-011`) or the `block_reason` (`passed` when not blocked), then one line per attempt,
  `attempt <number>: <outcome>`, then the lines
  `license_scan blocked: <blocked>` and `secret_scan flagged: <flagged>`,
  each value written as JSON (`true`, `false`, or `null` when the scan
  did not run, `D440`); then `model_call_error: <category>: <message>`
  when one is set, `surface: <message>` for each of `surface_report`'s
  `findings` when `block_reason` is `"surface_check_failed"`, `<criterion id>: <failure_detail.message>` for each
  `"fail"` criterion when `block_reason` is `"test_authoring_failed"` or
  `"verification_failed"`, each followed, when its `failure_detail` has
  them, by `  expected: <expected>` and `  actual: <actual>`, each value
  as `repr` cut to its first 300 characters (`D433`), then, for either of
  those two, `interface drift: <finding>` for each of the verification
  report's `interface_drift_findings` (`D445`; an absent field prints
  nothing), `<criterion id>: contradiction: <missing>`
  for each of `contradictions` when `block_reason` is
  `"spec_contradiction"`, `mutation_error: <message>` when the
  verification report's `mutation_error` is set (`D324`),
  `mutation: <score> (<killed>/<mutants>) < <threshold>` when its
  `mutation_score` is below its `mutation_threshold` (score with three
  decimals, threshold with two: `mutation: 0.605 (23/38) < 0.80`,
  `D419`), followed by `  survived: <description>` for each of its
  `mutation_survivors` (`D427`), and
  `license_scan not evaluated: <reason>` when the
  license scan's `evaluated` is false (read with dual dict-or-attribute
  access), then `removed <path>` for each of `removed_tests` (`D447`).

When `run_component_gates` raises `PreconditionFailure` (the spec
bundle cannot be built, for example a hard lint failure in the
component's own spec, `R-ASSEMBLE-005`), `main` prints one line to
stderr, `generate: <component-id>: <the exception's message>`, no
traceback, and returns `1` (`D425`).

**Exit codes:**

| Code | Meaning |
| --- | --- |
| `0` | The component ended verified: a provenance hit, a passing re-verification, or a passing attempt. |
| `1` | The result is `blocked`, whatever its `block_reason` (`D419`): the component is not verified, and its last verified files were kept (`R-GATE-013`). |
| `2` | Usage error: a missing `<component-id>` or `--model`, an unknown component, a non-integer `--seed`, a `--max-attempts` that is not an integer of at least `1`, an invalid `--format` or `--mode`, an invalid `[generate]` value, a `--reauthor` value `R-GATE-012` rejects, an unknown argument, a wrong first word, or a flag given last with no value. |
