# Asset `sql/rules.sql`

Kind `sql` (`specs/architecture/asset-kind-sql.md`), at
`gen/spec-linter/sql/rules.sql`, beside the module. Its seven named
queries, in file order, with their columns; each reads the
`graph-query-engine` views `nodes` and `edges`, and none has a
placeholder:

```
query deprecated_status(id, deprecated)
query reference_edges(source_id, edge_type, target_id)
query dependency_cycles(s, t)
query guarantee_references(source_id, target_id, guarantee_id, owner_component_id, listed)
query uncovered_requirements(id, owner_component_id)
query dangling_covers(source_id, target_id, owner_component_id)
query covered_targets(target_id)
```
