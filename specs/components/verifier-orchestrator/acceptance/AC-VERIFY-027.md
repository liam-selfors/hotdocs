# AC-VERIFY-027

Covers: R-VERIFY-019
Kind: generated-test

```gherkin
Given comp-qux whose qux() returns 2 * 2 and two generated-test
  criteria whose current cached tests assert qux.qux() == 4, the second
  also printing "WHERE-AM-I" and asserting
  (Path.cwd() / "specs").is_dir()
When verify runs
Then the first criterion is pass; the second is fail, failure_origin
  "test", a message starting "test fails in the mutation sandbox: " and
  containing "WHERE-AM-I" (a mutation run's working directory is the
  sandbox copy's gen/qux, which has no specs/, while the criterion run's
  is repo_root), and its committed file is deleted by test-supply's
  discard; mutation_error is None and mutation_score is not None
```
