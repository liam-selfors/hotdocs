# AC-MUT-015

Covers: R-MUT-009
Kind: generated-test

The scenario calls `score` with `HOTDOCS_MUTATION_JOBS` set to `1` and
`mutation_scorer.os.getloadavg` set (with pytest's `monkeypatch`) to
return `(0.0, 0.0, 0.0)`.

```gherkin
Given qux.py defining fill(), which sets i = 0 and, while i != 3, writes
  64 MiB of zero bytes to a new file in tempfile.gettempdir() named
  after a fresh uuid4 and sets i = i + 1, then returns i; and one test
  that sleeps 10 seconds, then asserts qux.fill() == 3
When score is called with that test
Then mutation_error is None, mutants is at least 1, the mutant
  "qux.py:<line of i + 1>: i + 1 -> i - 1" is killed and not in
  survivors, and score returns in under 90 seconds: that mutant never
  reaches 3 and writes without end, and its run is stopped at 2 GiB,
  well before the test's own limit of at least 100 seconds, and no file
  it wrote is left
