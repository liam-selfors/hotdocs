# R-AGENT-013

**R-AGENT-013** — Every command `check_import` or `run_scratch_tests`
  runs, on the host or through the container engine, MUST be started
  with `start_new_session=True`. Its cleanup MUST run in a `finally`
  around the wait, so an exception raised while it runs,
  `KeyboardInterrupt` included, ends it before it propagates: on the
  host, `run-environment`'s `kill_tree` of the command when it is still
  running; through the engine, `<engine> rm --force <name>`, then
  killing the client when it is still running
  (`specs/architecture/run-environment.md`, "A session of its own",
  `D463`).
