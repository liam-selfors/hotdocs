# R-GATE-016

**R-GATE-016** — On a non-sealed component's miss, right after
  `R-GATE-015`'s deletions, `run_component_gates` MUST delete each path
  in `check_provenance`'s `code_changes` that starts with
  `verification/<slug>/generated-test/` and exists, so that test is
  authored afresh rather than trusted, and list it in `removed_tests`
  with `R-GATE-015`'s, sorted (`D449`). When any path in `code_changes`
  starts with `gen/<slug>/`, the committed code changed since it was
  verified, so the miss MUST NOT be re-verified (`R-GATE-011`),
  whatever its reason: it proceeds as a miss (`R-GATE-002`) and the
  code is generated afresh. A `tests differ` or `records differ` miss
  with no such path is one `R-GATE-011` re-verifies, after these
  deletions. A result with no `code_changes` field counts as `[]`.
