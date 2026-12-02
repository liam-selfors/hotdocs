# AC-KSQL-003

Covers: R-KSQL-002
Kind: generated-test

`multi.sql` holds exactly these nine lines, each ending in `\n`:

```
CREATE OR REPLACE VIEW a AS SELECT 1 AS x;
CREATE TABLE t (x INT);
-- name: a
SELECT 2;
SELECT 3;
CREATE OR REPLACE VIEW b AS SELECT a,, b FROM t;
-- name: c
SELECT 'HTTPS://x' AS u, 's3://b/k' AS v, "http://not" AS w;
SELECT 4
```

```gherkin
Given tmp_path / "multi.sql"
When layout_errors(that path) is called
Then the result is exactly
  ["parse error: line 9: text after the last ;",
   "line 2: unexpected statement",
   "line 4: duplicate name a",
   "line 5: unexpected statement",
   "line 6: parse error: syntax error at or near \",\"",
   "forbidden: HTTPS://",
   "forbidden: s3://"]
```

Line 4's `SELECT 2` is named `a` like line 1's view; line 6's message
is DuckDB's; `"http://not"` is a quoted identifier, never forbidden.
