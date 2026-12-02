# R-KSQL-005

**R-KSQL-005** — When `<repo_root>/environments/sql/extensions.txt` is
a file, `provision` MUST set `lockfile_sha256` to `"sha256:"` and the
lowercase hex SHA-256 of its raw bytes, on every result. After a
version check that passes it reads the file's lines, stripped, blank
ones skipped. A line not matching `^[a-z0-9_]+( FROM community)?$` fails
with `reason` `sql environment: install <line> failed: not an extension`
before any install. Otherwise, when there is at least one line, it
creates `<ext>`, `repo_root.resolve() / ".hotdocs" / "env" / "sql" / "extensions"`,
with parents, and for each line in order runs `duckdb :memory:`
(`interface/library.md` "Running duckdb", killed after 300 seconds)
with the input `SET extension_directories=[<str(ext) as SQL string>];\nINSTALL <line>;\n`.
The first that exits non-zero ends `provision` with `ok` false and
`reason` `sql environment: install <line> failed: <its error line>`
(`timed out after 300 seconds` on a timeout); no later line runs.
