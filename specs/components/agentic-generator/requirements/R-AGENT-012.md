# R-AGENT-012

**R-AGENT-012** — A command `check_import` or `run_scratch_tests` runs
  on the host (`allow_unisolated_exec`) MUST be started with
  `run-environment`'s `containment()` prefix and `HOTDOCS_CONTAINED=1`,
  and MUST NOT run while there is no box and a `.py` file under
  `<root>/work` has an `unsafe_signals` finding, exactly as
  `specs/architecture/agent-sandbox.md`'s Isolation paragraph gives
  (`D459`).
