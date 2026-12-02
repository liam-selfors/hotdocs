# AC-KSQL-002

Covers: R-KSQL-002
Kind: generated-test

Each file below is written to its own path under `tmp_path`, exactly
as shown, every line ending in `\n` (`/` separates lines).

| File | Text | `layout_errors` |
| --- | --- | --- |
| `ok.sql` | `-- views` / `CREATE OR REPLACE VIEW nodes AS` / `SELECT * FROM {src} WHERE path LIKE '{root}/%';` / `-- name: cycles` / `WITH r AS (SELECT 1 AS s, 2 AS t) SELECT s, t FROM r;` | `[]` |
| `str.sql` | `CREATE OR REPLACE VIEW a AS SELECT 1 AS x;` / `-- name: q` / `SELECT 'abc;` | `["parse error: line 3: unclosed string"]` |
| `ident.sql` | `-- name: q` / `SELECT "a FROM t;` | `["parse error: line 2: unclosed string"]` |
| `com.sql` | `/* note` / `;` | `["parse error: line 1: unclosed comment"]` |

And `bad.sql`, written with `write_bytes` as `b"SELECT 1; -- \xff\n"`.

```gherkin
Given those files
When layout_errors is called on each
Then each result is exactly the list its row gives, and bad.sql gives
  exactly ["parse error: not UTF-8"]
And with PATH set to an empty directory (testing.md), ok.sql gives
  exactly ["sql needs duckdb >= 2.0.0"] and str.sql still gives
  exactly ["parse error: line 3: unclosed string"]
```
