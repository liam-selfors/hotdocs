# `VerificationReport`

```json
{
  "component_id": "comp-foo",
  "criteria": [
    { "id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass" },
    { "id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "llm-judge", "result": "skipped", "rationale": null },
    { "id": "AC-FOO-003", "covers": "R-FOO-003", "kind": "generated-test", "result": "pass",
      "test_authoring": { "model": "gpt-5", "seed": 0, "prompt_version": "v1", "cache_hit": false } }
  ],
  "requirement_results": { "R-FOO-001": "pass", "R-FOO-002": "fail", "R-FOO-003": "pass" },
  "interface_drift": false,
  "interface_drift_findings": [],
  "mutation_score": 0.92,
  "mutation_error": null,
  "mutation_threshold": 0.8,
  "mutation_mutants": 25,
  "mutation_killed": 23,
  "mutation_survivors": ["foo.py:12: a < b -> a >= b", "foo.py:30: x + 1 -> x - 1"],
  "assets": [{ "kind": "python", "path": ".", "definition_sha256": null,
    "adapter_sha256": "sha256:<hex>", "versions": { "python": "3.12.4" },
    "lockfile_sha256": null }],
  "drivers": [],
  "containment": "contained by sandbox-exec",
  "overall": "pass"
}
```

`mutation_score` is `null` for a sealed component (`R-VERIFY-017`),
when `mutation_error` is set (`specs/architecture/mutation-runs.md`) and
when an environment failed (`R-VERIFY-020`). `mutation_threshold` is the
score the verdict needs (`0.8`, or `0.9` with a freeform-derived
criterion), and `mutation_mutants` and `mutation_killed` are
`mutation-scorer`'s counts (`R-VERIFY-006`); all three are `null`
whenever `mutation_score` is. `mutation_survivors` is the scorer's
`survivors`: one description per mutant the tests did not kill, `[]`
when none ran.

`interface_drift_findings` says what drifted, one string per documented
callable that is missing or differs, such as
`run(a, b) is documented, but gen/foo/foo.py defines run(a)`, and is `[]`
exactly when `interface_drift` is `false` (`R-VERIFY-004`, `D445`).

`result` is `pass`, `fail` or `skipped`. `test_authoring` appears only
on a `generated-test` criterion that called `test_author` this run.

`covers` is the criterion's own `Covers:` value; `requirement_results`
is R-VERIFY-011's projection.

**`failure_detail`** (R-VERIFY-012), only on a failed `compiled` or
`generated-test` criterion:

```json
{ "id": "AC-FOO-004", "covers": "R-FOO-004", "kind": "compiled", "result": "fail",
  "failure_detail": { "message": "result.foo equals 5 failed", "expected": 5, "actual": 3 } }
```

**`failure_origin`** (R-VERIFY-019), exactly on a failed `compiled` or
`generated-test` criterion: `"test"` when no sound test could run for it
or it failed alone in the mutation sandbox,
`"environment"` when the run environment could not be provisioned
(`R-VERIFY-020`) or hotdocs itself raised while handling the criterion
(`R-VERIFY-021`), `"implementation"` when a test ran and failed.

**`assets`** and **`drivers`**: the run environment's (`R-VERIFY-020`);
both `[]` for a sealed component.

`containment` is the `note` of the `containment()` call this `verify`
made (`specs/architecture/run-environment.md`, `D459`), also when no
criterion's test then ran because of an `unsafe_signals` finding; it is
`null` only when `verify` made no such call (a sealed component, or one
with no `generated-test` or `compiled` criterion).
