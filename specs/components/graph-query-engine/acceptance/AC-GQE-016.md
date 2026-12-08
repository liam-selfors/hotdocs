# AC-GQE-016

Covers: R-GQE-010
Kind: generated-test

```gherkin
Given testing.md's SPLIT_TEXT
When graph_query_engine.split_sql(SPLIT_TEXT) is called
Then it returns exactly this list:
  [{"form": "query", "name": "first", "sql": "/* header; not a statement */\n-- name: first\nSELECT 'a;b' AS \"x;y\", 'it''s;' AS q;"},
   {"form": "view", "name": "v_1", "sql": " -- trailing; comment\ncreate or replace view v_1 AS SELECT 1 AS n;"},
   {"form": "query", "name": "second", "sql": "\n-- a note\n-- name: second\nWITH t AS (SELECT 2 AS m) SELECT m FROM t;"}]
  each string read as a Python literal
```
