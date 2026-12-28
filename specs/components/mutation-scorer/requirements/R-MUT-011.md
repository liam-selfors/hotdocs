# R-MUT-011

**R-MUT-011** — When an exception reaches `score` while mutant jobs
  run, `KeyboardInterrupt` and `SystemExit` included, each job MUST end
  its current run through that run's cleanup (`R-MUT-007`) and start no
  other run, and `score` MUST wait for every job before the exception
  propagates unchanged, so no run outlives `score` (`D467`).
