# AC-KSQL-001

Covers: R-KSQL-001
Kind: generated-test

```gherkin
Given the module kind_sql and its source, read from
  Path(kind_sql.__file__) and parsed with ast.parse
When its names and every Import and ImportFrom node are examined
Then KIND == "sql", GATE_VERSION == "kind-sql@1.0.0",
  TIMEOUT_SECONDS == 30, AssetError is a subclass of Exception and
  str(AssetError("x")) == "x", and no imported module name, before its
  first ".", is duckdb, socket, http, urllib, multiprocessing or one
  starting "hotdocs"
```
