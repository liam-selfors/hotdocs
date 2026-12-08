# AC-LINT-045

Covers: R-LINT-020
Kind: generated-test

```gherkin
Given testing.md's named-query helpers, no nodes rows, and edges rows
  ("a", "b", "depends_on"), ("b", "c", "depends_on"),
  ("c", "a", "depends_on"), ("d", "a", "depends_on"),
  ("w", "d", "depends_on"), ("e", "f", "realizes") and
  ("f", "e", "realizes")
When run("dependency_cycles", ...) is called with those tables
Then it returns the nine rows {"s": x, "t": y} for x and y each of
  "a", "b" and "c", ordered by s then t: (a, a), (a, b), (a, c),
  (b, a), (b, b), (b, c), (c, a), (c, b), (c, c)

Given edges rows ("a", "b", "depends_on") and ("b", "c", "depends_on")
When run("dependency_cycles", ...) is called
Then it returns []
```
