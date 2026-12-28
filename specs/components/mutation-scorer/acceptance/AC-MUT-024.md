# AC-MUT-024

Covers: R-MUT-010
Kind: generated-test

The scenario uses `run-environment.md`'s stand-in tools: the stand-in
sandbox-exec, with `HOTDOCS_CONTAINED` deleted and
`HOTDOCS_MUTATION_JOBS` set to `1`. `gen/qux/qux.py` is exactly
`def a(x):\n    return x + 1\n`, and the one test asserts
`qux.a(1) == 2`.

```gherkin
Given that test
When score is called with it
Then mutation_score is 1.0, sandbox-exec.log has at least three lines
  that are not the probe (the baseline, the coverage run and the
  mutant's run), and every one of them holds "(deny file-write*)" and a
  cwd= that ends "/gen/qux"
```
