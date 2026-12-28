# `ProvenanceCheckResult`

```json
{
  "hit": true,
  "reason": null,
  "verification_report": { "...": "a VerificationReport" },
  "license_scan": { "...": "a LicenseScanResult" },
  "secret_scan": { "...": "a SecretScanResult" },
  "environment_changes": [],
  "environment_error": null,
  "code_changes": [],
  "notes": []
}
```

`verification_report`/`license_scan`/`secret_scan` are populated only
when `hit` is `true`, or on a miss whose `reason` is `environment
unavailable` (`D468`) — `null` on any other miss, never a partial or
best-guess value (`R-PROVCHECK-003`). On a hit, all three are the
matching `.provenance.json`'s own fields, copied verbatim — this
component never recomputes or summarizes them.

`reason` is `null` on a hit; on a miss, the first that applies, in this
order: `no manifest`, `R-PROVCHECK-011`'s `dependency code differs`,
`R-PROVCHECK-016`'s `depends_on changed`, `R-PROVCHECK-012`'s
`hash formula differs` or else `spec_bundle_hash differs`, `R-PROVCHECK-013`'s `gates differ` or else `gate_versions
differ`,
then `R-PROVCHECK-010`'s `environment differs` or else `assets differ` or
`drivers differ`, then `R-PROVCHECK-015`'s `hash formula differs`,
`code differs`, `tests differ` and `records differ`, then
`llm-judge results not trusted`, then `R-PROVCHECK-009`'s
`environment unavailable`: an environment that can't be read is
reported only when every later check passes (`D468`).

`environment_changes` is a list of strings, `[]` except on a miss
whose `reason` is `environment differs`, where it names each difference
`R-PROVCHECK-014` lists, such as `python: pygments 2.19.2 -> 2.20.0`
(`D412`). It is never `null`.

`environment_error` is `null` except on a miss whose `reason` is
`environment unavailable`, where it is `run-environment`'s
`failure_message`, such as
`browser environment: launching chromium failed: exit code 1`: the
current environment could not be set up, so it was not compared, and
everything else about the record matched (`D448`, `D468`).

`code_changes` is a sorted list of repo-relative paths, never `null`:
each file under `gen/<slug>/` or `verification/<slug>/generated-test/`
that was added, removed or changed since the manifest was written
(`R-PROVCHECK-015`, `D449`), such as
`verification/foo/generated-test/test_ac_foo_001.py`: a path
`provenance-writer`'s `code_files` lists, so never a `.provenance.json`
or anything under `__pycache__`. It is `[]` when
nothing changed, when there is no manifest, or when the manifest
records no `code_files`.

`notes` is a list of strings, never `null`: `[]` except when
`R-PROVCHECK-016` could not compare `depends_on`, when it holds the one
line `couldn't compare depends_on: <why>` (`D454`).
