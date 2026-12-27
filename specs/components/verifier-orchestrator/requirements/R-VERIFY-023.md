# R-VERIFY-023

**R-VERIFY-023** — Every criterion run MUST be started with
  `start_new_session=True`, and its cleanup (`kill_tree` when it is
  still running, then `end_marked`) MUST run in a `finally` around the
  wait, so an exception raised in `verify` while a run is going,
  `KeyboardInterrupt` included, ends the run and its descendants before
  it propagates (`specs/architecture/run-environment.md`, "A session of
  its own", `D463`).
