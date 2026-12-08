# AC-KSQL-008

Covers: R-KSQL-007
Kind: generated-test

```gherkin
Given testing.md's t.sql and run = asset_runner(<t.sql>)
When run("kinds", [{}, {"t": [
    {"s": "x", "b": True, "i": 1, "f": 1.5, "j": [1], "n": None},
    {"s": None, "b": False, "i": 2, "f": 2.5, "j": {"a": 1}, "n": None}]}])
  is called
Then it returns two rows, each exactly {"s": "VARCHAR", "b": "BOOLEAN",
  "i": "BIGINT", "f": "DOUBLE", "j": "JSON", "n": "VARCHAR"}
And run("typed", [{}, {"things": {"columns": {"d": "DATE",
  "price": "DECIMAL(6,2)", "tags": "VARCHAR[]", "meta": "JSON",
  "flag": "BOOLEAN"}, "rows": [{"d": "2024-02-28", "price": "1.25",
  "tags": ["x"], "meta": {"k": [1]}, "flag": True}]}}]) ==
  [{"next_day": "2024-02-29", "twice": "2.50", "tags": ["x"],
  "meta": {"k": [1]}, "flag": True}]
And run("none", [{}, {"empty": {"columns": {"a": "BIGINT"}, "rows": []}}])
  == [{"n": 0}]
And with tables {"t": [{"s": 1}, {"s": "x"}]}, {"t": [{"i": 1}, {"i": 1.5}]},
  {"t": []} and {"t": [{"a": 1}, {"b": 1}]}, run("kinds", [{}, <tables>])
  raises AssetError "mixed types in t.s", "mixed types in t.i",
  "no rows for t; give columns" and "rows of t differ in keys"
```
