# AC-MUT-018

Covers: R-MUT-008
Kind: generated-test

The scenarios call `score` with `HOTDOCS_CONTAINED` set to `1` (the
caller contains the runs, so they have no write rule) and
`HOTDOCS_MUTATION_JOBS` set to `1`, and set `os.getloadavg` (with
pytest's `monkeypatch`) to return `(0.0, 0.0, 0.0)`. `gen/qux/qux.py` is exactly
`def a(x):\n    return x + 1\n`.

```gherkin
Given a test file with test_fast, which sleeps 5 seconds only when
  qux.a(1) == 0 and asserts qux.a(1) in (2, 0), and test_slow, which
  sleeps 1 second and asserts True
When score is called with that file
Then mutants is 1 and killed is 1: test_fast took well under a second
  unmutated, so its limit is 2 seconds, and the mutant's 5 seconds pass
  it, though they are well inside the mutant's own limit of more than
  10 seconds

Given a test file with one test that sleeps 6 seconds, then 6 seconds
  more only when qux.a(1) == 0, and asserts qux.a(1) in (2, 0)
When score is called with that file
Then mutants is 1, killed is 0 and survivors is ["qux.py:2: x + 1 ->
  x - 1"]: 12 seconds are inside both that test's limit and the mutant's,
  each at least 60 seconds

Given os.cpu_count set to return 4 and os.getloadavg to return (1.5, 0.0,
  0.0), a marker file outside repo_root, and one test that appends a line
  to the marker, then sleeps 60 seconds when qux.a(1) == 0, and asserts
  qux.a(1) in (2, 0)
When score is called with that test
Then killed is 1 and the marker has exactly 3 lines: a load of 1.5 on 4
  CPUs is not high, so the timed-out mutant is not run again
