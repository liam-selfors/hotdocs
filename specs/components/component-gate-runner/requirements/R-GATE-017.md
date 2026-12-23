# R-GATE-017

**R-GATE-017** — With `reverify_only` true, `run_component_gates` MUST
  never call `spec-bundle-assembler`'s `assemble` or `generation-loop`'s
  `run_attempts`, on any path (`D451`). A short-circuiting hit is
  returned as usual. A sealed component whose
  `provenance-checker`'s `check_sealed_provenance(component_id,
  repo_root)` result has `hit` true is a short-circuiting hit
  (`D453`): `provenance_hit` true, `blocked` false, `verification`
  that result's `verification_report`, and `verify` and
  `write_sealed_provenance` never called, so a run that finds nothing
  stale changes no file. Any other sealed component runs as `R-GATE-007`
  says.
  A hit `R-GATE-012` sends on, or a non-sealed miss whose `reason` is
  `environment differs`, `dependency code differs`, `hash formula
  differs`, `gates differ`, `tests differ` or `records differ` and none
  of whose `code_changes` starts with `gen/<slug>/` (`R-GATE-016`), is
  re-verified as `R-GATE-011` says. When that re-verification passes,
  the result is `R-GATE-011`'s. Otherwise the result is `blocked`:
  `block_reason` `"reverify_failed"` when the re-verification ran and
  did not pass, or `"reverify_refused"` for any other miss, such as
  `spec_bundle_hash differs`, `no manifest`, `code differs` or
  `gate_versions differ`, with `verify` never called. `miss_reason` is the
  check's `reason`. A blocked run calls `write_provenance` never and
  leaves `gen/<slug>/` and `verification/<slug>/` exactly as they were
  before it, `R-GATE-015`'s removals included (`R-GATE-013`).
  `R-GATE-014`'s contradiction check comes first, as on any miss.
