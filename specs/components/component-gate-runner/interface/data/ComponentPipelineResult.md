# `ComponentPipelineResult`

```json
{
  "component_id": "comp-foo",
  "provenance_hit": false,
  "reverified": false,
  "blocked": true,
  "block_reason": "verification_failed",
  "model_call_error": null,
  "surface_report": null,
  "verification": { "...": "a VerificationReport" },
  "attempts": [{"number": 1, "outcome": "verification_failed", "...": "generation-loop's attempt entry"}],
  "contradictions": [],
  "license_scan": { "...": "a LicenseScanResult" },
  "secret_scan": { "...": "a SecretScanResult" },
  "removed_tests": [],
  "miss_reason": null,
  "notes": []
}
```

Every nested value is the dependency's own, never copied or converted.

A short-circuiting hit (`R-GATE-001`) is a `check_provenance` result
whose `hit` is true, whose `verification_report.overall` is `"pass"`
and whose `license_scan.blocked` is not `true`. Then `provenance_hit` is
`true`, `verification`/`license_scan`/`secret_scan` are that result's
`verification_report`/`license_scan`/`secret_scan`, `blocked` is
`false`, `attempts` is `[]`, and the other fields are `null`. Otherwise
`provenance_hit` is `false` and the scans are the two scanners'
results.

On a non-sealed miss (`R-GATE-004`), `verification` is the loop's last
`verification_report` (`null` when none ran), `surface_report` the
loop's last `surface_report` (`null` when none was made: `D359`) and
`attempts` the loop's `attempts` list. When the loop's `passed` is true, `blocked` is
`false` and `block_reason` and `model_call_error` are `null`, whatever
its `generation_result` holds. Otherwise `blocked` is `true` and
`block_reason` follows the last attempt's `outcome` (`R-GATE-004`):
`"model_call_error"` for `generation_failed`, `"surface_check_failed"`
for `surface_failed`, `"test_authoring_failed"` when a criterion is
`"fail"` and each such one's `failure_origin` is `"test"`, else the outcome; `stop_reason` is never consulted.
`model_call_error` is the loop's last `generation_result.model_call_error`
(a `{category, message}` value) when `block_reason` is
`"model_call_error"`, else `null`.

After a refreshed record (`R-GATE-019`, `R-GATE-020`, `D462`, `D465`)
`reverified` is `true` as below, `verification` and the scans being the
committed manifest's. `block_reason` `"environment_failed"` means a
rerun's every failing criterion had `failure_origin` `"environment"`, so
nothing was regenerated; `verification` is that rerun's report.

After a passing re-verification (`R-GATE-011`), `reverified` is
`true`, `blocked` is `false`, `attempts` is `[]`, `verification` and
the scans are the re-verification's, `miss_reason` is the check's
`reason`, and the other fields are `null` or `false`. On every other path `reverified` is `false`.

For a sealed component (`R-GATE-007`), `verification` is `verify`'s
report and `attempts` is `[]`; `blocked` is `true`, with `block_reason`
`"verification_failed"`, exactly when that report's `overall` is
`"fail"`, and otherwise `false` with `block_reason` `null`;
`model_call_error` and `surface_report` are `null`.

`blocked` concerns generation and verification only.
Whether `license_scan.blocked` and `secret_scan.flagged` stop a merge is
`hotdocs verify`'s decision (`D371`).

`contradictions` is `open_contradictions`' list on a non-sealed miss
(`R-GATE-014`), and `[]` on a short-circuiting hit, for a sealed
component, or when the call raised. With `block_reason`
`"spec_contradiction"`, `verification`, `surface_report`, the scans and
`model_call_error` are `null` and `attempts` is `[]`.

`removed_tests` holds, as `str` with `/` separators, the paths relative
to `repo_root` of the generated tests deleted on this run: those no
criterion asks for any more (`R-GATE-015`) and those `check_provenance`
reported changed since they were verified (`R-GATE-016`), together
sorted as strings, `[]` when none, on every path.

`notes` is `check_provenance`'s `notes` on a non-sealed miss (`[]`
when absent), followed by the line `R-GATE-019` or `R-GATE-020` writes
before regenerating, as on `sys.stderr`, or `R-GATE-021`'s line, and `[]`
otherwise (`D454`, `D462`, `D465`).

`miss_reason` is `check_provenance`'s `reason` on a non-sealed miss,
and `null` on a short-circuiting hit or for a sealed component
(`D451`). With `reverify_only` (`R-GATE-017`), `block_reason` is
`"reverify_refused"` when the miss is not one it may re-verify, with
`verification`, the scans and `surface_report` `null`, and
`"reverify_failed"` when the re-verification ran and did not pass, with
`verification` and the scans its own. `"model_needed"` (`R-GATE-021`, `D471`), for a sealed
component too, has them `null`.

Returned as a dict with exactly these keys.
