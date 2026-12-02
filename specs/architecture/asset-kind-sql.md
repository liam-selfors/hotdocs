---
id: arch-asset-kind-sql
title: Asset kind sql
status: draft
owners: [pipeline-team]
depends_on: []
---

# Asset kind `sql`

DuckDB SQL a component's Python runs through `duckdb`: views and named
queries kept in their own file, so mutation reaches them and criteria
can run them against JSON fixtures (`D405`). `comp-kind-sql` is its
adapter.

## Layout

The asset is one UTF-8 file, usually `sql/<name>.sql`. The **scan**
reads it left to right: `'...'` is a string (`''` inside it is a
quote), `"..."` a quoted identifier, `--` a comment to the end of the
line and `/* ... */` a comment; outside them a `;` ends a statement. A
**statement** is the text from the end of the previous one up to and
including its `;`, comments kept. Each statement, after its leading
whitespace and comments, is one of:

- a **view**, `CREATE OR REPLACE VIEW <name> AS <query>`;
- a **named query**, a `SELECT` or `WITH` query whose leading comments
  include the line `-- name: <name>`.

A `<name>` matches `[a-z_][a-z0-9_]*` and is unique in the file. A view
may read only views before it. A **placeholder** is `{<p>}`, `<p>`
matching `[a-z_][a-z0-9_]*`, anywhere in the text, strings included; the
caller replaces each with its value before running anything.

`layout_errors` returns `["parse error: not UTF-8"]` alone for a file
that is not UTF-8. Otherwise, in order: `parse error: line <n>:
unclosed string` or `unclosed comment` and nothing more; then
`parse error: line <n>: text after the last ;`; then, per statement in
order, the first that applies of `line <n>: unexpected statement`
(neither form above), `line <n>: duplicate name <name>` and `line <n>:
parse error: <message>`, the last from DuckDB's parser
(`json_serialize_sql`) on the query with each placeholder replaced by
`x`; then one `forbidden: <scheme>` per string starting `http://`,
`https://` or `s3://` (case-insensitive), `<scheme>` as written.
`<n>` is 1 plus the number of `\n` before the statement's (or the
problem's) first character. An empty list means the layout is valid.

## Environment

The DuckDB command-line program, minimum version 2.0.0, version from
`duckdb --version` (`v2.0.1 (Cyanoptera) 8d78114e90` reports `2.0.1`);
`provision` reports `sql needs duckdb >= 2.0.0` when `duckdb` is not on
`PATH` or is older. The lockfile is `environments/sql/extensions.txt`,
when the project commits it: one extension per line, `<name>` or
`<name> FROM community`. `provision` installs each into
`<repo_root>/.hotdocs/env/sql/extensions/` with
`SET extension_directory=...` then `INSTALL ...` (the one step allowed
the network), reporting `sql environment: install <line> failed:
<message>`. Without the file there are no extensions and
`lockfile_sha256` is null.

## Surface

Every view's and named query's name. The interface file lists one per
line in a fenced block, with its columns:

    view nodes(id, title, status, kind, owner_component_id)
    query cycles(s, t)

`surface(asset_file)["names"]` is the sorted list of names.

## Running criteria

`asset_runner(path)` returns `run(name, args)`, `args` being `[]`,
`[params]` or `[params, tables]`:

- `params` maps each placeholder to its text; a placeholder of the file
  not in it raises `AssetError("missing parameter <p>")`.
- `tables` maps a table name to its rows, a list of objects with the
  same keys, or to `{"columns": {<column>: <type>}, "rows": [...]}`.
  For a plain list each column's type comes from its non-null values:
  string `VARCHAR`, boolean `BOOLEAN`, integer `BIGINT`, other number
  `DOUBLE`, list or object `JSON`, all null `VARCHAR`; mixed types raise
  `AssetError("mixed types in <table>.<column>")`, and an empty list
  `AssetError("no rows for <table>; give columns")`.

`run` starts one `duckdb -json :memory:` process with a new empty
current directory, environment `PATH` and `HOME` (that directory) only,
and sends on standard input: `SET extension_directory`, autoinstall and
autoload off, `LOAD` of each lockfile extension, then each table
created with its columns and filled from a JSON file, then the file's
views in order up to `name` (all of them for a named query), then
`SELECT * FROM <name>` or the named query. It returns the result's rows
as dicts, as the CLI's JSON mode renders them: `DATE`, `DECIMAL` and
`HUGEINT` (what `sum` of integers returns) come back as strings. A
view's rows are sorted by `json.dumps(row, sort_keys=True)`; a named
query's keep their order. A failing run raises `AssetError` with the
first non-empty line of standard error (`Catalog Error: Table with name
x does not exist!`); after 30 seconds, `AssetError("timed out after 30
seconds")`; a name that is no view or named query,
`AssetError("no entry <name>")`.

    run = asset_runner("sql/rules.sql")
    run("cycles", [{}, {"edges": [{"source_id": "a", "target_id": "b"}]}])  # -> []

## Strength check

Mutation. The scan's tokens outside strings, quoted identifiers and
comments are read left to right, longest operator first (`<=`, `>=`,
`<>`, `!=`, `:=`, `->>`, `->`, `||`, `::`). Each of these is a site:

- `=`→`<>`, `<>`→`=`, `!=`→`=`, `<`→`>=`, `>`→`<=`, `<=`→`>`, `>=`→`<`;
- the words, case-insensitive: `AND`↔`OR`, `TRUE`↔`FALSE`, `min(`↔`max(`,
  `NOT` removed, `DISTINCT` removed, `IS NULL`→`IS NOT NULL`,
  `LEFT JOIN`→`JOIN`, and a `JOIN` with no join word before it→`LEFT JOIN`;
- an integer literal `n` (digits not touching a letter, `_` or `.`)→`n+1`;
- `+`↔`-` after a number, `)`, `]` or a name other than `SELECT`,
  `WHERE`, `AND`, `OR`, `NOT`, `ON`, `WHEN`, `THEN`, `ELSE`, `AS`, `BY`,
  `IN`, `IS`, `CASE` or `HAVING`.

Sites are listed in text order; each `description` is
`<line>: <token> -> <swap>`, `(removed)` for a removal.

## Test author guidance

Call SQL through the component's own functions as its interface says,
or through the `asset_runner` fixture: `run = asset_runner("<declared
path>")`, then `run("<name>", [params, tables])` with plain JSON
fixtures, comparing the rows with exact expected values. Build every
table a query reads; give `{"columns": ..., "rows": []}` for an empty
one. Expect a `sum` of integers, a `DATE` and a `DECIMAL` as strings,
as Running criteria says. Never start
`duckdb` yourself or search the `.sql` text for words: a test that
passes because a word is present checks nothing. Catch failures as
`pytest.raises(Exception, match=...)` on the message.

## Generator guidance

Write only views (`CREATE OR REPLACE VIEW <name> AS ...;`) and named
queries (`-- name: <name>` on the line before a `SELECT` or `WITH`
query), each ended by `;` on its last line, in an order where each view
reads only earlier ones. No `INSTALL`, `LOAD`, `SET`, `PRAGMA`,
`ATTACH`, `COPY`, `CREATE TABLE` or other statement: extensions and
settings are the Python caller's. No URL in any string. Write values
the caller varies as placeholders such as `{repo_root}`, and keep
every decision (filters, joins, comparisons) in SQL, not in Python
around it.
