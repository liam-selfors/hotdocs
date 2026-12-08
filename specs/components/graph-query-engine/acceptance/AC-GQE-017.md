# AC-GQE-017

Covers: R-GQE-010
Kind: generated-test

```gherkin
Given each text below, as a Python string literal
When split_sql(text) is called
Then it raises ValueError whose message contains the line shown:
  "SELECT 'abc;\n" -> "line 1";
  "-- name: q\nSELECT 1;\n/* never closed;\n" -> "line 3";
  "\n\n-- name: q\nSELECT \"x;\n" -> "line 4";
  "-- name: q\nSELECT 1;\n\nDROP TABLE t;\n" -> "line 4";
  "-- name: q\n/* c */ INSERT INTO t VALUES (1);\n" -> "line 2";
  "-- name: Bad\nSELECT 1;\n" -> "line 2";
  "-- name: q\nSELECT 1;\n-- x\nSELECT 2\n" -> "line 4";
  "SELECT 1;\n" -> "line 1"
And split_sql("") and split_sql("-- only\n/* c */\n") each return []
```
