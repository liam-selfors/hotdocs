# AC-LINT-048

Covers: R-LINT-021
Kind: generated-test

```gherkin
Given testing.md's named-query helpers, nodes rows
  ("AC-A-001", None, None, "acceptance", "comp-a"),
  ("AC-A-002", None, None, "acceptance", "comp-a"),
  ("CS-X-001", None, None, "capability_scenario", None),
  ("R-A-001", None, None, "requirement", "comp-a"),
  ("P-X", "X", "draft", "capability", None) and
  ("comp-a", "A", "draft", "component", None), and edges rows
  ("AC-A-001", "R-A-001", "covers"), ("AC-A-002", "R-NOPE", "covers")
  twice, ("CS-X-001", "P-NOPE", "covers"), ("CS-X-001", "P-X", "covers"),
  ("AC-GONE-001", "comp-a", "covers") and
  ("comp-a", "R-MISSING", "depends_on")
When run("dangling_covers", ...) is called with those tables
Then it returns exactly
  [{"source_id": "AC-A-002", "target_id": "R-NOPE", "owner_component_id": "comp-a"},
   {"source_id": "AC-GONE-001", "target_id": "comp-a", "owner_component_id": None},
   {"source_id": "CS-X-001", "target_id": "P-NOPE", "owner_component_id": None}]
```
