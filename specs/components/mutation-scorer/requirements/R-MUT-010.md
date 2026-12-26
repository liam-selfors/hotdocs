# R-MUT-010

**R-MUT-010** — `score` MUST call `run-environment`'s `containment()`
  once and start every baseline, faulty-test, coverage and mutant run
  with its prefix and `HOTDOCS_CONTAINED=1`: a mutant's runs with
  `prefix(writable=<the job's tmp>)`, whose working directory is
  `<that tmp>/gen/<slug>`, and the baseline, faulty-test and coverage
  runs with `prefix()` (`specs/architecture/run-environment.md`,
  "Containing a run", `D459`). Whenever `tool` is null it MUST run one
  job, and when `contained` is false it MUST also make no mutant on a line `signalling_lines` gives for
  its file, counting each such Python site in `signal_sites_skipped`.
  `containment` is that call's `note`.
