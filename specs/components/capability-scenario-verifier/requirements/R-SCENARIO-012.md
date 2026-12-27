# R-SCENARIO-012

**R-SCENARIO-012** — Every scenario's test run MUST be started with
  `start_new_session=True`, and its cleanup (`kill_tree` when it is
  still running, then `end_marked`) MUST run in a `finally` around the
  wait, so an exception raised while a run is going,
  `KeyboardInterrupt` included, ends the run and its descendants before
  it propagates (`specs/architecture/run-environment.md`, "A session of
  its own", `D463`).
