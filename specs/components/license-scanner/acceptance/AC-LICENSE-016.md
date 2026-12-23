# AC-LICENSE-016

Covers: R-LICENSE-012
Kind: generated-test

```gherkin
Given gen/foo/foo.py holding a 300-token function unrelated to the
  corpus,
  specs/components/foo/acceptance/fixtures/helper.py holding a
  300-token function, and a corpus (via VAR_LICENSE_CORPUS_PATH) whose
  one entry holds every 9-token window hash of helper.py
When scan("comp-foo", repo_root) is called
Then similarity_score is above 0.3

Given the same without the fixtures directory
When scan("comp-foo", repo_root) is called
Then similarity_score is below 0.1
```
