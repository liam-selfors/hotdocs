# AC-LINT-047

Covers: R-LINT-021
Kind: generated-test

```gherkin
Given testing.md's named-query helpers, nodes rows
  ("R-A-001", None, None, "requirement", "comp-a"),
  ("R-A-002", None, None, "requirement", "comp-a") twice,
  ("R-B-001", None, None, "requirement", "comp-b"),
  ("AC-A-001", None, None, "acceptance", "comp-a") and
  ("comp-a", "A", "draft", "component", None), and edges rows
  ("AC-A-001", "R-A-001", "covers") and ("comp-a", "R-A-002", "depends_on")
When run("uncovered_requirements", ...) is called with those tables
Then it returns exactly [{"id": "R-A-002", "owner_component_id": "comp-a"},
  {"id": "R-B-001", "owner_component_id": "comp-b"}]
```
