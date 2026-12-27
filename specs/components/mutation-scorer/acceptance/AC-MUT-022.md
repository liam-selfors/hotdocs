# AC-MUT-022

Covers: R-MUT-008
Kind: generated-test

The scenario calls `score` with `HOTDOCS_CONTAINED` set to `1` and
`HOTDOCS_MUTATION_JOBS` set to `1`. `gen/qux/qux.py` is exactly
`def n():\n    return 1 + 1\n`, so its one mutant makes `n()` return
`0`. The one test file holds a function-scoped fixture `ready` that
loops `while qux.n() != 2: time.sleep(0.1)` and returns `True`, then
`test_n(ready)` asserting `qux.n() >= 0`. With the mutant the fixture
never returns, so the test body never starts.

```gherkin
Given that test file
When score is called with it
Then it returns within 120 seconds, mutants is 1, killed is 1 and
  survivors is []
```
