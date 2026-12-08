# AC-KDS-002

Covers: R-KDS-002
Kind: generated-test

Files, each written to its own path under `tmp_path`:

- `utf.json`, with `write_bytes`: `b'{"title": "\xff"}\n'`
- `syntax.json`: the three lines `{`, `  "type" "object"`, `}`
- `empty.json`: the empty text `""`
- `list.json`: the one line `[1]`
- `text.json`: the one line `"object"`
- testing.md's `m.schema.json` and `t.schema.json`

```gherkin
Given those files
When layout_errors is called on each
Then utf.json gives exactly ["parse error: not UTF-8"], syntax.json
  gives ["parse error: line 2: Expecting ':' delimiter"], empty.json
  gives ["parse error: line 1: Expecting value"], list.json and
  text.json each give ["schema must be an object"], and m.schema.json
  and t.schema.json each give []
```
