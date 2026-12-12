# Library

```
load_views(con: duckdb.DuckDBPyConnection, repo_root: Path) -> None
split_sql(text: str) -> list[dict]
```

`load_views` creates (or replaces) all eight views — `nodes`, `edges`,
`component_docs`, `component_context`, `component_provenance`,
`component_size`, `bundle_size`, `decision_lineage` — on `con`, scoped to the spec corpus under
`repo_root`, from the asset `sql/views.sql` beside the module
(`interface/assets/views.sql.md`). It needs no DuckDB extension and
makes no network call: a caller passes a plain `duckdb.connect()` and
installs or loads nothing first (`D414`). `duckpgq` is not required.

**The frontmatter relation** that replaces
`read_yaml_frontmatter('<glob>', filename:=true)` when the glob matches
files (`R-GQE-007`):

1. Take the matched paths in the order
   `SELECT file FROM glob('<glob>') ORDER BY file` returns.
2. For each, read the text as UTF-8. It has frontmatter when it starts
   with `---\n` and a later line is exactly `---`; the frontmatter is
   the text between, parsed with `yaml.safe_load`. Skip a file with no
   frontmatter, a YAML error, or a result that is not a mapping.
3. Each kept file gives a row: its mapping's keys as strings, in file
   order, without any key `filename`, then `filename` (the path).
4. `payload` is `json.dumps(rows, default=str, ensure_ascii=False)`.
   `structure` is the first element of the JSON array
   `SELECT json_structure(?::JSON)` returns for `payload`, with its key
   `filename` moved last and every `"NULL"` type replaced by
   `"VARCHAR"`.
5. The relation is
   `(SELECT unnest(from_json('<payload>', '<[structure] as JSON>'), recursive := true))`,
   each literal with `'` doubled.

So a string is `VARCHAR`, a list of strings `VARCHAR[]`, a boolean
`BOOLEAN`, a key a file lacks `NULL`, and `filename` is the last column.
With no kept file, the relation is the empty one `R-GQE-007` gives.

`split_sql` splits the text of any `sql` asset into its statements,
each `{"form": "view" | "query", "name": str, "sql": str}`, in file
order (`R-GQE-010`); `spec-linter` uses it for its own asset.

Implements: `specs/architecture/graph-query-engine.md`, `specs/architecture/graph-query-engine-fixture.md`
