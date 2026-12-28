# AC-MUT-021

Covers: R-MUT-008
Kind: generated-test

The scenario calls `score` with `HOTDOCS_CONTAINED` set to `1` and
`HOTDOCS_MUTATION_JOBS` set to `1`. `gen/qux/qux.py` is exactly
`def a(x):\n    return x + 1\n\n\ndef b(x):\n    return x * 2\n`. The
one test file holds a module-scoped fixture `slow` that sleeps 2.5
seconds and returns 1, then `test_a(slow)` asserting
`isinstance(qux.a(1), int)` and `test_b(slow)` asserting
`isinstance(qux.b(3), int)`, in that order.

```gherkin
Given that test file
When score is called with it
Then mutants is 2, killed is 1, mutation_score is 0.5, and survivors
  is ["qux.py:2: x + 1 -> x - 1"]
```
