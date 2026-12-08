# AC-KSQL-004

Covers: R-KSQL-003
Kind: generated-test

```gherkin
Given testing.md's r.sql and c.sql, tmp_path / "dup.sql" holding
  exactly "CREATE OR REPLACE VIEW a AS SELECT 1 AS x;\n-- name: a\nSELECT 2;\n",
  and tmp_path / "bad.sql" written as b"SELECT 1; -- \xff\n"
When surface is called on each, with PATH set to an empty directory
  (testing.md)
Then r.sql gives exactly {"names": ["active", "by_size", "totals"]},
  c.sql gives exactly {"names": ["busy", "open_tasks", "owner_load"]},
  and dup.sql (a duplicate name) and bad.sql (not UTF-8) each give
  exactly {"names": []}
```
