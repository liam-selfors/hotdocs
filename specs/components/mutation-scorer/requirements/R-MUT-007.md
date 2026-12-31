# R-MUT-007

**R-MUT-007** — Every baseline, faulty-test and mutant run MUST be
  marked and, whether it exits or times out, ended as
  `specs/architecture/run-environment.md`'s "Timeouts" and "Ending a run"
  state (`D428`), so no process a run started outlives `score`, by
  calling `run-environment`'s `kill_tree` and `end_marked` and never a
  process listing of its own (`D459`). `kill_tree(pid)` MUST be called
  only for a run whose `poll()` is `None` once its wait ends, never for
  a run that has exited and been reaped; `end_marked` MUST be called
  after every run (`D466`).
