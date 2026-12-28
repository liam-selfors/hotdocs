# AC-MUT-011

Covers: R-MUT-008
Kind: generated-test

A *marker* is a file outside `repo_root` whose path is written into the
test's source. The scenarios call `score` with `HOTDOCS_MUTATION_JOBS`
set to `1` and `HOTDOCS_CONTAINED` set to `1` (with pytest's
`monkeypatch`), so no run gets the macOS write rule and a run may write
the marker, and set `mutation_scorer.os.getloadavg` (with pytest's
`monkeypatch`) to return the load each names, `os.cpu_count()` being the
real one. `gen/qux/qux.py` is exactly `def a(x):\n    return x + 1\n`.

```gherkin
Given a load of (0.0, 0.0, 0.0), a test that asserts qux.a(1) in (2, 0)
  and sleeps 60 seconds when qux.a(1) == 0, and a second test, in the
  same file, asserting True and sleeping 2 seconds
When score is called with that file
Then it returns in under 15 seconds with mutants 1, killed 1 and
  survivors []: the first test passed in well under a second unmutated,
  so its limit is 2 seconds, and the mutant's hang is caught there
  rather than at the mutant's limit of over 20 seconds

Given a load of (os.cpu_count() + 1.0, 0.0, 0.0), and one test that
  asserts qux.a(1) in (2, 0) and, when qux.a(1) == 0 and the marker does
  not exist, creates the marker and sleeps 60 seconds
When score is called with that test
Then it returns in under 60 seconds with mutants 1, killed 0 and
  survivors ["qux.py:2: x + 1 -> x - 1"]: the mutant timed out while
  the machine was loaded, ran once more alone, and passed

Given a load of (0.0, 0.0, 0.0), and one test that asserts
  qux.a(1) in (2, 0), appends a line to the marker, and sleeps 60
  seconds when qux.a(1) == 0
When score is called with that test
Then mutants is 1, killed is 1, survivors is [], and the marker has
  exactly 3 lines: the baseline, the coverage run, and the mutant's one
  run, never rerun on an unloaded machine
