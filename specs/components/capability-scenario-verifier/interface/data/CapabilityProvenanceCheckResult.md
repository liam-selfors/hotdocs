# `CapabilityProvenanceCheckResult`

```json
{
  "hit": true,
  "reason": null,
  "capability_scenario_report": { "P-ZERO-EDIT": { "overall": "pass", "scenarios": [] } },
  "environment_changes": []
}
```

`capability_scenario_report` is a `CapabilityScenarioReport` holding
just the one `P-id`. `check_capability_provenance` sets it, copied from
the committed record, exactly when `hit` is `true`, and `null`
otherwise. `run_capability_gates` returns a hit unchanged; after a
fresh run it returns `hit` `false` with the fresh report, since nothing
was reused (`R-SCENARIO-004`). The shape mirrors `provenance-checker`'s
`ProvenanceCheckResult` so `provenance-tracker` reads both the same way.

`reason` is `null` on a hit, and on a miss the first of these that
applies (`R-SCENARIO-004`, `D443`): `no record`, `gate version differs`,
`content differs`, `model is not a model id`, `environment failure
recorded`, `environment differs`. After a fresh run it is the reason the
check gave, or `rerun requested` (`R-SCENARIO-010`).

`environment_changes` is a list of strings, `[]` except when `reason` is
`environment differs`; then it names each difference between the
record's `environment` and the current one, in this order:

1. `python: lockfile changed` when `lockfile_sha256` differs;
2. for each name `<n>` in either `versions`, sorted (a side lacking it
   counts as `{}`), and each key `<k>` of either side's `versions[<n>]`,
   sorted, whose two values differ:
   - when both values are objects, one line for each `<p>` in either,
     sorted, whose values differ: `<n>: <p> <old> -> <new>`, or
     `<n>: <p> added (<new>)`, or `<n>: <p> removed (<old>)`;
   - else, when both sides have `<k>` and both values are strings,
     `<n>: <k> <old> -> <new>`;
   - else `<n>: <k> changed`.

A value is written as itself when it is a string, else as `json.dumps`
of it.

## The committed record

`verification/capabilities/<capability_id>/.provenance.json`
(`R-SCENARIO-006`):

```json
{
  "capability_id": "P-ZERO-EDIT",
  "gate_version": "capability_scenario_verifier@5.0.0",
  "content_hash": "sha256:...",
  "environment": {
    "lockfile_sha256": null,
    "versions": { "python": { "python": "3.14.10", "packages": { "pytest": "9.2.0" } } }
  },
  "realizing_components": ["comp-cache-manager"],
  "capability_scenario_report": { "P-ZERO-EDIT": { "overall": "pass", "scenarios": [] } },
  "model": "claude-sonnet-5",
  "seed": 0
}
```
