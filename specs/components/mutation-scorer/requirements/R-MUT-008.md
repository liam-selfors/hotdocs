# R-MUT-008

**R-MUT-008** — Each mutant's runs MUST be exactly `mutation-runs.md`'s
  "Coverage", "A mutant's runs" and "A timed-out mutant" (`D457`): one
  coverage run of the unmutated copy after a passing baseline; for a
  Python site, the tests covering its line first, fastest first, then
  the rest, each run with `-x`, under one time limit across the
  mutant's runs; a mutant that reaches its limit run once more, alone,
  after every other mutant, and killed only if it fails or times out
  again. The score, `mutants`, `killed` and `survivors` MUST be those of
  running every test against every mutant: the order and `-x` only
  decide how soon a kill is seen.
