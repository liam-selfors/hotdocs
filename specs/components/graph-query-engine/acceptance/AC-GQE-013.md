# AC-GQE-013

Covers: R-GQE-002
Kind: generated-test

```gherkin
Given the fixture corpus of specs/architecture/graph-query-engine-fixture.md
  written under a temporary repo_root
When load_views runs and edges is queried
Then it has exactly ten rows, which as a set of
  (source_id, target_id, edge_type) are ("comp-foo", "comp-bar",
  "depends_on"), ("comp-foo", "P-X", "realizes"), ("comp-bar", "P-X",
  "realizes"), ("comp-foo", "VAR-X", "uses_var"), ("comp-foo",
  "G-BAR-001", "depends_on_guarantees"), ("AC-FOO-001", "R-FOO-001",
  "covers"), ("CS-X-001", "P-X", "covers"), ("CS-X-002", "P-X",
  "covers"), ("D2", "D1", "supersedes") and ("D2", "D1", "builds_on")
```
