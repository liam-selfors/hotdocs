# R-PROBE-011

**R-PROBE-011** — Before the stub run (`R-PROBE-005`), `probe` MUST call
  `run-environment`'s `containment()`, loaded by path from the tool
  root's `gen/run-environment/run_environment.py`, and start the stub
  run with its `prefix()` and `HOTDOCS_CONTAINED=1`
  (`specs/architecture/run-environment.md`, "Containing a run",
  `D459`). When `contained` is false and `unsafe_signals` finds anything
  in the test source (written to a file first), there is no stub run:
  each finding is one `unsafe_signal` finding, severity `error`, with
  its line and the finding's text as message.
