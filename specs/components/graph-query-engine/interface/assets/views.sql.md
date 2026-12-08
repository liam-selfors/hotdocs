# Asset `sql/views.sql`

Kind `sql` (`specs/architecture/asset-kind-sql.md`), at
`gen/graph-query-engine/sql/views.sql`, beside the module. Its eight
views, in file order, with their columns (`interface/data/`):

```
view nodes(id, title, status, kind, owner_component_id)
view edges(source_id, target_id, edge_type)
view component_docs(id, title, status, body)
view component_context(component_id, purpose)
view component_provenance(component_id, spec_bundle_hash, verification_report, license_scan, secret_scan, provenance_hit)
view component_size(component_id, word_count)
view decision_lineage(id, last_ratified_commit)
view bundle_size(component_id, generator_words, criterion_words_max)
```

`component_docs` and `component_provenance` also pass through every
other field of the files they read. Its one placeholder is
`{repo_root}`.
