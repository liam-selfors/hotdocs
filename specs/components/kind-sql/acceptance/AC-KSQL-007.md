# AC-KSQL-007

Covers: R-KSQL-006
Kind: generated-test

```gherkin
Given testing.md's r.sql and ITEMS, and run = asset_runner(<r.sql>)
When run is called
Then run("active", [{"state": "on"}, ITEMS]) == [{"id": "a", "size": 5},
  {"id": "b", "size": 2}] (a view's rows sorted)
And run("totals", [{"state": "on"}, ITEMS]) == [{"n": 2, "total": "7"}]
  (sum gives a HUGEINT, a string)
And run("by_size", [{"state": "on"}, ITEMS]) == [{"id": "b"}, {"id": "a"}]
  (a named query's order kept)
And run("active", [{"state": "off"}, ITEMS]) == [{"id": "c", "size": 1}]
And run("by_size", [{}, ITEMS]) and run("by_size", []) each raise
  AssetError "missing parameter state"
And run("nothing", []) raises AssetError "no entry nothing"
And after r.sql is rewritten as "SELECT 1;\n", run("active", [])
  raises AssetError "invalid layout: line 1: unexpected statement"
```
