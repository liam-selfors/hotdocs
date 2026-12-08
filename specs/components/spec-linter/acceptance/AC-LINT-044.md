# AC-LINT-044

Covers: R-LINT-020
Kind: generated-test

```gherkin
Given testing.md's named-query helpers, nodes rows
  ("A", None, "deprecated", "decision", None),
  ("A", None, "draft", "decision", None),
  ("B", None, "draft", "component", None) and
  ("C", None, None, "requirement", "comp-x"), and edges rows
  ("comp-b", "comp-a", "depends_on") twice, ("comp-a", "P-X", "realizes"),
  ("comp-a", "VAR-X", "uses_var"), ("AC-A-001", "R-A-001", "covers") and
  ("comp-a", "G-B-001", "depends_on_guarantees")
When run("deprecated_status", ...) and run("reference_edges", ...) are
  called with those tables
Then deprecated_status returns [{"id": "A", "deprecated": True},
  {"id": "B", "deprecated": False}, {"id": "C", "deprecated": False}]
And reference_edges returns [{"source_id": "comp-a", "edge_type":
  "realizes", "target_id": "P-X"}, {"source_id": "comp-a", "edge_type":
  "uses_var", "target_id": "VAR-X"}, {"source_id": "comp-b",
  "edge_type": "depends_on", "target_id": "comp-a"}]
```
