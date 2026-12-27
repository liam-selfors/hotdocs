# AC-MUT-020

Covers: R-MUT-008
Kind: generated-test

The scenarios call `score` with `HOTDOCS_CONTAINED` set to `1` and
`HOTDOCS_MUTATION_JOBS` set to `1`. `gen/qux/qux.py` is exactly
`def a(x):\n    return x + 1\n`, so its one mutant is
`qux.py:2: x + 1 -> x - 1`. In each test file, test_covers asserts
`isinstance(qux.a(1), int)`, which runs line 2 and passes with or
without the mutant, and test_reads never calls `qux.a`: it reads
`Path(qux.__file__).read_text()`, so it does not cover line 2.

```gherkin
Given os.getloadavg set (with pytest's monkeypatch) to return (0.0, 0.0,
  0.0), and a test file with test_covers and a test_reads that asserts
  "x + 1" is in the text
When score is called with that file
Then mutation_error is None, mutants is 1, killed is 1 and survivors is
  []: test_reads runs after test_covers, against the mutant

Given os.cpu_count set to return 4 and os.getloadavg to return (100.0,
  100.0, 100.0), and a test file with test_covers and a test_reads that
  sleeps 60 seconds when "x - 1" is in the text and otherwise asserts
  True
When score is called with that file
Then mutation_error is None, mutants is 1, killed is 1 and survivors is
  []: the mutant times out under a high load, runs once more alone, and
  times out again with the mutant in place
```
