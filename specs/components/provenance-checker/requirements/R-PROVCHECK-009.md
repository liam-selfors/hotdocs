# R-PROVCHECK-009

**R-PROVCHECK-009** — A component's current assets and drivers values
  MUST be the `assets` and `drivers` of `run-environment`'s
  `prepare(component_id, repo_root)`, whose `close()` is called at once
  (`D383`); a sealed component's (`R-PROVCHECK-007`) are `[]` and `[]`,
  with no call. `current_provenance_key` returns them as `assets` and
  `drivers`. `check_provenance` computes them itself, only once `gate_versions`
  match and either `spec_bundle_hash` matches or `R-PROVCHECK-011`'s
  parts test applies, and MUST miss when the
  manifest's `assets` differs (reason `assets differ`, or
  `R-PROVCHECK-010`'s `environment differs`), or when its `drivers`
  differs (reason `drivers differ`, or `environment differs`), checked
  in that order. A manifest with no `assets` field, or `null`, compares
  as `[]` and misses with `assets differ`; one with no `drivers` field,
  or `null`, compares as `[]`.
  When `prepare` reports `ok` false, nothing is compared: `check_provenance`
  MUST go on with `R-PROVCHECK-015`'s checks and the judge check as if
  the environment matched, return the first of those that misses, and
  when none does, miss with reason `environment unavailable`,
  `environment_error` its `failure_message`, and `verification_report`,
  `license_scan` and `secret_scan` the manifest's own, as on a hit
  (`D448`, `D468`).
  A component is sealed here exactly when its `component.md` frontmatter
  has the line `sealed: true`, whatever else it holds or lacks; an absent
  `component.md` declares no assets and no drivers, is not sealed, and
  by its absence alone never makes `check_provenance` miss or raise. The
  judge check misses with `llm-judge results not trusted` only when the
  manifest's `verification_report.criteria` holds an `llm-judge` entry
  and `R-PROVCHECK-002` doesn't trust it; a report with no `criteria`, or
  an empty one, passes it.
