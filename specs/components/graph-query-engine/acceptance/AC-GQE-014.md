# AC-GQE-014

Covers: R-GQE-007
Kind: generated-test

```gherkin
Given repo_root, an empty temporary directory with no specs/ and no
  verification/ directory
When load_views(con, repo_root) runs
Then it raises nothing, and each of nodes, edges, component_docs,
  component_context, component_provenance, component_size, bundle_size
  and decision_lineage exists and returns 0 rows
```
