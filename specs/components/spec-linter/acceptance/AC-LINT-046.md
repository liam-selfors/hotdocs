# AC-LINT-046

Covers: R-LINT-020
Kind: generated-test

```gherkin
Given testing.md's named-query helpers, nodes rows
  ("G-BAR-001", None, None, "guarantee", "comp-bar"),
  ("G-BAZ-001", None, None, "guarantee", "comp-baz") and
  ("comp-bar", "Bar", "draft", "component", None), and edges rows
  ("comp-foo", "comp-bar", "depends_on"),
  ("comp-qux", "comp-baz", "depends_on"),
  ("comp-foo", "G-BAR-001", "depends_on_guarantees"),
  ("comp-foo", "G-BAZ-001", "depends_on_guarantees"),
  ("comp-foo", "G-NONE-001", "depends_on_guarantees") twice and
  ("comp-foo", "comp-baz", "realizes")
When run("guarantee_references", ...) is called with those tables
Then it returns exactly
  [{"source_id": "comp-foo", "target_id": "G-BAR-001", "guarantee_id": "G-BAR-001", "owner_component_id": "comp-bar", "listed": True},
   {"source_id": "comp-foo", "target_id": "G-BAZ-001", "guarantee_id": "G-BAZ-001", "owner_component_id": "comp-baz", "listed": False},
   {"source_id": "comp-foo", "target_id": "G-NONE-001", "guarantee_id": None, "owner_component_id": None, "listed": False}]
```
