# R-KSQL-006

**R-KSQL-006** — `asset_runner(asset_file)` MUST return a callable
`run(name: str, args: list)` that reads `asset_file` as it is at each
call, `params` being `args[0]` and `tables` `args[1]` when present,
else `{}`, and checks in this order:

1. A structural error: `AssetError("invalid layout: <the first>")`.
2. `name` no view or named query: `AssetError("no entry <name>")`.
3. The first placeholder of the file, in text order, not a key of
   `params`: `AssetError("missing parameter <p>")`.
4. `tables` (`R-KSQL-007`).
5. `duckdb` not found: `AssetError("sql needs duckdb >= 2.0.0")`.

It then runs `duckdb -json :memory:` with the input
`interface/library.md` "The run script" states, a placeholder `{p}`
replaced by `str(params[p])`. A timeout raises
`AssetError("timed out after <TIMEOUT_SECONDS> seconds")`; a non-zero
exit raises `AssetError(<its error line>)`. Otherwise stdout is read as
successive JSON values and the last, a list of row objects, is the
result, each row a `dict` as the CLI's JSON mode wrote it; a view's rows
are sorted by `json.dumps(row, sort_keys=True)` and a named query's
keep their order. Stdout with no JSON value raises
`AssetError("duckdb printed no result")`.
