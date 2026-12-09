# R-VERIFY-006

**R-VERIFY-006** — The mutation score MUST be `mutation-scorer`'s
  `score(component_id, repo_root, tests, environment)`, `tests` the
  files of the `generated-test` criteria whose `result` is `pass`, in
  criterion order, and `environment` the run environment
  (`R-VERIFY-020`, `D383`). The overall verdict MUST be `fail` when its
  `mutation_error` is set, or when the score falls below 0.8, or 0.9
  when a `generated-test` criterion is freeform-derived, written with
  no Given/When/Then block (`specs/architecture/acceptance-criteria.md`,
  `D80`). The report MUST carry that threshold as `mutation_threshold`
  and the scorer's `mutants` and `killed` as `mutation_mutants` and
  `mutation_killed`, and its `survivors` as `mutation_survivors` (`[]`
  when no mutant ran, `D427`), so a failure can say which gate failed and by how
  much (`D419`); all three are `null` whenever `mutation_score` is.
