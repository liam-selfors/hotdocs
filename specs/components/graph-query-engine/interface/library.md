# Library

```
load_views(con: duckdb.DuckDBPyConnection, repo_root: Path) -> None
split_sql(text: str) -> list[dict]
```

`load_views` creates (or replaces) all eight views — `nodes`, `edges`,
`component_docs`, `component_context`, `component_provenance`,
`component_size`, `bundle_size`, `decision_lineage` — on `con`, scoped to the spec corpus under
`repo_root`, from the asset `sql/views.sql` beside the module
(`interface/assets/views.sql.md`). Requires the `yaml` community extension be installed and
loaded on `con` before calling (this component does not install it
itself) — **literally `INSTALL yaml FROM community` then
`LOAD yaml`, never a bare `INSTALL yaml`** (`D135`). `duckpgq` is not
required.

`split_sql` splits the text of any `sql` asset into its statements,
each `{"form": "view" | "query", "name": str, "sql": str}`, in file
order (`R-GQE-010`); `spec-linter` uses it for its own asset.

Implements: `specs/architecture/graph-query-engine.md`, `specs/architecture/graph-query-engine-fixture.md`
