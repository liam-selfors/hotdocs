# AC-VERIFY-039

Covers: R-VERIFY-020
Kind: generated-test

```gherkin
Given comp-qux with one generated-test criterion,
  specs/components/qux/acceptance/fixtures/broken.py holding
  "raise RuntimeError('boom')\n", no cached test, and a test_author
  stand-in that records each call
When verify runs with that test_author
Then that criterion is fail with failure_origin "environment" and
  failure_detail.message exactly
  "fixture specs/components/qux/acceptance/fixtures/broken.py failed to import: RuntimeError: boom",
  the stand-in was never called, and mutation_score is None
```
