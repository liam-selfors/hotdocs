# R-VERIFY-021

**R-VERIFY-021** — An exception that `verify`'s own handling of one
  `compiled` or `generated-test` criterion raises MUST fail that
  criterion alone, never end `verify` (`D456`). That handling is every
  step `R-VERIFY-001`, `R-VERIFY-002` and `R-VERIFY-014` take for it:
  compiling or supplying its test, `test-supply`'s `discard`, and
  running the test and reading its result. Only an `Exception` is caught;
  `KeyboardInterrupt` and `SystemExit` still end `verify`.

  The criterion is then `fail`, with `failure_origin` `"environment"`,
  since neither the code nor its test is at fault and generating again
  cannot help, and `failure_detail`
  `{"message": "<file>: <ExceptionType>: <text>", "expected": null, "actual": null}`:
  `<file>` its acceptance file relative to `repo_root`,
  `specs/components/<slug>/acceptance/<file name>`, `<ExceptionType>`
  the exception's class name and `<text>` its `str()`. Every other
  criterion is handled as usual, the report is returned as for any
  failed criterion, so `overall` is `"fail"` (`R-VERIFY-005`), and the
  exception's file is not among the tests `mutation-scorer` is given
  (`R-VERIFY-006`).
