# AC-MUT-023

Covers: R-MUT-008
Kind: generated-test

The scenario calls `score` with `HOTDOCS_CONTAINED` set to `1` and
`HOTDOCS_MUTATION_JOBS` set to `1`. `gen/qux/qux.py` is exactly
`def n():\n    return 1 + 1\n`. The one test file holds `test_wait()`,
whose body loops `while qux.n() != 2: time.sleep(0.1)` and then asserts
`True`, and twenty tests `test_pad_<i>()` (`<i>` from 0 to 19) that
each sleep 0.5 seconds and call nothing in `qux`, so the baseline takes
at least 10 seconds and the mutant's limit is at least 100 seconds.

```gherkin
Given that test file
When score is called with it
Then it returns within 60 seconds, mutants is 1, killed is 1 and
  survivors is []
```
