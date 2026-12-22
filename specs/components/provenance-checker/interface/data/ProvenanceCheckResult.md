# `ProvenanceCheckResult`

```json
{
  "hit": true,
  "reason": null,
  "verification_report": { "...": "a VerificationReport" },
  "license_scan": { "...": "a LicenseScanResult" },
  "secret_scan": { "...": "a SecretScanResult" },
  "environment_changes": [],
  "environment_error": null
}
```

`verification_report`/`license_scan`/`secret_scan` are populated only
when `hit` is `true` — `null` on a miss, never a partial or
best-guess value (`R-PROVCHECK-003`). On a hit, all three are the
matching `.provenance.json`'s own fields, copied verbatim — this
component never recomputes or summarizes them.

`reason` is `null` on a hit; on a miss, the first that applies, in this
order: `no manifest`, `R-PROVCHECK-011`'s `dependency code differs`,
`R-PROVCHECK-012`'s `hash formula differs` or else `spec_bundle_hash
differs`, `R-PROVCHECK-013`'s `gates differ` or else `gate_versions
differ`,
then `R-PROVCHECK-009`'s `environment unavailable`, or
`R-PROVCHECK-010`'s `environment differs` or else `assets differ` or
`drivers differ`, then `llm-judge results not trusted`.

`environment_changes` is a list of strings, `[]` except on a miss
whose `reason` is `environment differs`, where it names each difference
`R-PROVCHECK-014` lists, such as `python: pygments 2.19.2 -> 2.20.0`
(`D412`). It is never `null`.

`environment_error` is `null` except on a miss whose `reason` is
`environment unavailable`, where it is `run-environment`'s
`failure_message`, such as
`browser environment: launching chromium failed: exit code 1`: the
current environment could not be set up, so the record was not
compared at all (`D448`).
