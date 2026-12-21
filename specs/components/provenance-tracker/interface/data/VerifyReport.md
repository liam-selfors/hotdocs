# `VerifyReport`

```json
{
  "scope": "blast-radius",
  "ready": false,
  "components": {
    "comp-foo": { "...": "a ProvenanceCheckResult" }
  },
  "capabilities": {
    "P-ZERO-EDIT": { "...": "a CapabilityProvenanceCheckResult" }
  },
  "secret_scan": { "...": "a SecretScanResult, or null" },
  "not_ready_reasons": ["comp-foo: no provenance for current spec state (no manifest) — run hotdocs generate comp-foo"]
}
```

`scope` is `"blast-radius"` when `check_readiness` was called with
`changed_ids`, `"whole-corpus"` otherwise (`R-TRACK-009`). `components`
and `capabilities` are keyed by id, each value copied verbatim from
`provenance-checker`'s `ProvenanceCheckResult` or
`capability-scenario-verifier`'s `run_capability_gates` result
(`CapabilityProvenanceCheckResult`) respectively — never recomputed or
summarized by this component, except that a component run again under
`R-TRACK-018`, or a capability under `R-TRACK-019`, has that
requirement's entry. `secret_scan` is the one fresh
repository scan (`R-TRACK-016`), never a component's stored one. `ready` (`R-TRACK-010`) is `true` only if
every component is a hit with a passing result, every capability's report
has `overall` `"pass"`, whether it was a hit or run afresh, or a
component or capability `R-TRACK-018` or `R-TRACK-019` ran again and
found ready, and the
secret scan, when one was due, ran and is not flagged. `not_ready_reasons`
names every failing or missing entry, human-readable.
