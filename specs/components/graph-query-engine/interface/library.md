# Library

```
load_views(con: duckdb.DuckDBPyConnection, repo_root: Path) -> None
```

Creates (or replaces) all eight views — `nodes`, `edges`,
`component_docs`, `component_context`, `component_provenance`,
`component_size`, `bundle_size`, `decision_lineage` — on `con`, scoped to the spec corpus under
`repo_root`. Needs no DuckDB extension and makes no network call:
a caller passes a plain `duckdb.connect()` and installs or loads
nothing first (`D405`). `duckpgq` is not required.

Each `read_yaml_frontmatter('<glob>', filename:=true)` in the view SQL
is a relation `load_views` builds itself by parsing frontmatter with
PyYAML: one row per matched file that opens with a `---` block parsing
to a YAML mapping, its keys as columns (a string `VARCHAR`, a list of
strings `VARCHAR[]`, a boolean `BOOLEAN`, a key the file lacks `NULL`),
then `filename`.

Implements: `specs/architecture/graph-query-engine.md`, `specs/architecture/graph-query-engine-fixture.md`
