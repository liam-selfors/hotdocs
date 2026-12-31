# AC-VERIFY-043

Covers: R-VERIFY-024
Kind: generated-test

comp-qux has two generated-test criteria with current cached tests and
no interface drift. `gen/mutation-scorer/mutation_scorer.py` under
`repo_root` is a stand-in whose `score` appends a line to
`<tmp>/score.log` and returns a result with mutation_score 0.1.

```gherkin
Given both cached tests pass
When verify("comp-qux", repo_root, mutate=False) runs
Then overall is "pass", mutation_score, mutation_error,
  mutation_mutants, mutation_killed and mutation_threshold are null,
  mutation_survivors is [], both criteria are "pass", and score.log
  does not exist

Given the second cached test fails
When verify("comp-qux", repo_root, mutate=False) runs
Then overall is "fail", that criterion is "fail", and score.log does
  not exist

Given both cached tests pass
When verify("comp-qux", repo_root) runs
Then overall is "fail", mutation_score is 0.1, and score.log has one
  line
```
