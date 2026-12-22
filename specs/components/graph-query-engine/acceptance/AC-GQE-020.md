# AC-GQE-020

Covers: R-GQE-002
Kind: generated-test

```gherkin
Given the fixture corpus of specs/architecture/graph-query-engine-fixture.md
  written under a temporary repo_root, plus
  specs/components/foo/acceptance/README.md holding "# Notes", a blank
  line and "Covers: R-FOO-002"
When load_views runs and edges is queried
Then it has exactly 3 rows whose edge_type is "covers", none with
  source_id "" or target_id "R-FOO-002"
```
