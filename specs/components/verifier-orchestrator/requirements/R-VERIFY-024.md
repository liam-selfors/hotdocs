# R-VERIFY-024

**R-VERIFY-024** — `verify` MUST take the keyword argument `mutate`,
  default `True` (`D462`). With `mutate` false, every criterion is
  supplied and run exactly as with `mutate` true, `mutation-scorer`'s
  `score` is never called, `mutation_score`, `mutation_error`,
  `mutation_mutants`, `mutation_killed` and `mutation_threshold` are
  `null`, `mutation_survivors` is `[]`, and `overall` follows from the
  criteria and the interface drift check alone: `pass` exactly when no
  criterion is `fail` and `interface_drift` is false.
