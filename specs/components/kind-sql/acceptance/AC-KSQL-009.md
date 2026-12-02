# AC-KSQL-009

Covers: R-KSQL-006
Kind: generated-test

```gherkin
Given testing.md's b.sql, whose view later reads a table that does not
  exist, and run = asset_runner(<b.sql>)
When run is called
Then run("good", []) == [{"x": 1}] (only views up to good run)
And run("later", []) and run("q", []) (a named query runs every view)
  each raise AssetError whose str is exactly
  "Catalog Error: Table with name nope does not exist!"
And with PATH set to an empty directory (testing.md), run("good", [])
  raises AssetError "sql needs duckdb >= 2.0.0"
```
