# AC-MUT-010

Covers: R-MUT-008
Kind: generated-test

Each test appends its own name and a newline to a log file outside
`repo_root`, whose path is written into the test's source, and the
scenario calls `score` with `HOTDOCS_MUTATION_JOBS` set to `1`.

```gherkin
Given qux.py defining a(x) returning x + 1 and then b(x) returning
  x * 3, a test file test_b.py with test_b asserting qux.b(2) == 6 and
  a test file test_a.py with test_a asserting qux.a(1) == 2
When score is called with [test_b.py, test_a.py], in that order
Then mutation_score is 1.0, mutants is 2, survivors is [], and the log
  is exactly the lines test_b, test_a, test_b, test_a, test_a, test_b:
  the baseline and the coverage run each run both, the mutant of a runs
  only test_a and the mutant of b only test_b, each stopping at its
  first failure
