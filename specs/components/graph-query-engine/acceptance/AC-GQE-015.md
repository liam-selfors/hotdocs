# AC-GQE-015

Covers: R-GQE-009
Kind: generated-test

```gherkin
Given the fixture corpus of specs/architecture/graph-query-engine-fixture.md
  and then testing.md's EXTENDED files, written under a temporary
  repo_root
When load_views runs and bundle_size is queried
Then its rows, as a set of (component_id, generator_words,
  criterion_words_max), are exactly ("foo", 38, 41), ("bar", 12, 0) and
  ("baz", 7, 11)
```
