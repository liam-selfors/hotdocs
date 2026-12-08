# R-KSQL-002

**R-KSQL-002** — `layout_errors(asset_file)` MUST return the structural
errors (`interface/library.md` "Statements"), with DuckDB's parse
messages among them, then the forbidden messages:

1. Not UTF-8, or an unclosed string or comment: that one message alone.
2. DuckDB check: each view and named query with no structural error of
   its own is checked in one `duckdb -json :memory:` process
   (`interface/library.md` "Running duckdb") whose input is
   `SET autoinstall_known_extensions=false;\n`,
   `SET autoload_known_extensions=false;\n` and, per checked statement
   in order, `SELECT json_serialize_sql(<q>) AS r;\n`, `<q>` its query
   with every placeholder replaced by `x`, as SQL string. Its stdout is
   one JSON array per check, in order, read as successive JSON values;
   a check whose `[0]["r"]["error"]` is true gives
   `line <n>: parse error: <its "error_message">`, `<n>` the statement's
   line, in that statement's place among the per-statement messages
   (it has no other). With `duckdb` not found
   the checks give the one message `sql needs duckdb >= 2.0.0`, and a
   timeout or other stdout the one message
   `parse error: duckdb check failed`, after every statement's message.
3. Forbidden: per string token in text order whose text after its
   opening `'` starts, ignoring case, with `http://`, `https://` or
   `s3://`, `forbidden: <those characters as written>`. Quoted
   identifiers and comments are never forbidden.
