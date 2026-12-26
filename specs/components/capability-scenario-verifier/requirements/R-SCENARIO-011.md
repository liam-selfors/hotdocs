# R-SCENARIO-011

**R-SCENARIO-011** — `run_capability_scenarios` and
  `rerun_capability_scenarios` MUST each call `run-environment`'s
  `containment()` once per call, before any scenario runs, and start
  every scenario's test run with its `prefix()` and
  `HOTDOCS_CONTAINED=1` (`specs/architecture/run-environment.md`,
  "Containing a run", `D459`). When `contained` is false, a scenario
  whose files, in the order "When a run is not contained" gives, have an
  `unsafe_signals` finding is not run: its entry is `fail` with
  `"environment": true` and `reason`
  `not run while test runs are not contained: <first finding>`.
