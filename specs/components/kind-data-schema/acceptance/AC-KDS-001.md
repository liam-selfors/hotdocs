# AC-KDS-001

Covers: R-KDS-001
Kind: generated-test

```gherkin
Given the module kind_data_schema and its source, read from
  Path(kind_data_schema.__file__) and parsed with ast.parse
When its names and every Import and ImportFrom node are examined
Then KIND == "data-schema", GATE_VERSION == "kind-data-schema@1.0.0",
  AssetError is a subclass of Exception, and no imported module name,
  before its first ".", is subprocess, socket, http, urllib,
  multiprocessing or one starting "hotdocs"
```
