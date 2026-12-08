# AC-KSQL-010

Covers: R-KSQL-006
Kind: generated-test

```gherkin
Given the logging fake duckdb (testing.md); root = (tmp_path /
  "proj").resolve() holding environments/sql/extensions.txt exactly
  "spatial\nh3 FROM community\n" and gen/demo/sql/q.sql exactly
  "-- views\nCREATE OR REPLACE VIEW v AS SELECT '{p}' AS a;\nCREATE OR REPLACE VIEW w AS SELECT * FROM v;\n"
When asset_runner(<q.sql>)("v", [{"p": "it"}, {"e": [{"k": "x"}]}]) is
  called
Then it returns [{"a": 1}] and log.txt's lines are exactly, in order:
  "ARGS -json :memory:",
  "SET extension_directories=['<root>/.hotdocs/env/sql/extensions'];",
  "SET autoinstall_known_extensions=false;",
  "SET autoload_known_extensions=false;", "LOAD spatial;", "LOAD h3;",
  "CREATE TABLE \"e\" (\"k\" VARCHAR);", a line fully matching
  r"INSERT INTO \"e\" SELECT \* FROM read_json\('/.+/t0\.json', format='array', columns=\{'k': 'VARCHAR'\}\);",
  "-- views", "CREATE OR REPLACE VIEW v AS SELECT 'it' AS a;",
  "SELECT * FROM \"v\";"
And with the hanging fake (testing.md) and
  monkeypatch.setattr(kind_sql, "TIMEOUT_SECONDS", 1), the same call
  raises AssetError "timed out after 1 seconds"
```
