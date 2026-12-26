# R-VERIFY-022

**R-VERIFY-022** — `verify` MUST call `run-environment`'s
  `containment()` once, before any criterion runs, and start every
  criterion run with its `prefix()` and `HOTDOCS_CONTAINED=1`
  (`specs/architecture/run-environment.md`, "Containing a run",
  `D459`). When `contained` is false, a `generated-test` or `compiled`
  criterion whose test file or any `.py` file of `gen/<slug>/` has an
  `unsafe_signals` finding is not run, and fails with `failure_origin`
  `"environment"` and `failure_detail`
  `{"message": "not run while test runs are not contained: <first finding>", "expected": null, "actual": null}`, the
  files read in the order "When a run is not contained" gives. Such a
  criterion gives `mutation-scorer` no test.
  The report's `containment` is that call's `note`.
