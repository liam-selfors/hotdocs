# AC-LINT-049

Covers: R-LINT-031
Kind: generated-test

```gherkin
Given testing.md's named-query helpers, no nodes rows, and edges rows
  ("AC-1", "R-1", "covers"), ("AC-2", "R-1", "covers"),
  ("AC-3", "P-X", "covers") and ("comp-a", "R-2", "depends_on")
When run("covered_targets", ...) is called with those tables
Then it returns exactly [{"target_id": "P-X"}, {"target_id": "R-1"}]
```
