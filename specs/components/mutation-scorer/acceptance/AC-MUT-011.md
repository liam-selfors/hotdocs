# AC-MUT-011

Covers: R-MUT-008
Kind: generated-test

A *marker* is a file outside `repo_root` whose path is written into the
test's source. The scenarios call `score` with `HOTDOCS_MUTATION_JOBS`
set to `1`.

```gherkin
Given qux.py defining a(x) returning x + 1, and one test that asserts
  qux.a(1) in (2, 0) and, when qux.a(1) == 0 and the marker does not
  exist, creates the marker and sleeps 60 seconds
When score is called with that test
Then it returns in under 60 seconds with mutants 1, killed 0 and
  survivors [the site of x + 1]: the mutant timed out once, ran once
  more alone, and passed

Given the same qux.py and one test that asserts qux.a(1) in (2, 0),
  appends a line to the marker, and sleeps 60 seconds when
  qux.a(1) == 0
When score is called with that test
Then mutants is 1, killed is 1, survivors is [], and the marker has
  exactly 4 lines: the baseline, the coverage run, and the mutant's two
  runs
