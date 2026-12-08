# AC-LINT-050

Covers: R-LINT-038
Kind: generated-test

```gherkin
Given testing.md's named-query helpers, no nodes rows and no edges rows
When run(name, [{}, {"nodes": nodes(), "edges": edges()}]) is called for
  each name of "deprecated_status", "reference_edges",
  "dependency_cycles", "uncovered_requirements", "dangling_covers",
  "guarantee_references" and "covered_targets"
Then each returns []
And run("no_such_query", [{}, {"nodes": nodes(), "edges": edges()}])
  raises an exception whose message contains "no entry no_such_query"
```
