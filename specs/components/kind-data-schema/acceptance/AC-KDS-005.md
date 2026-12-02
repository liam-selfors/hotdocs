# AC-KDS-005

Covers: R-KDS-004
Kind: generated-test

```gherkin
Given testing.md's m.schema.json and t.schema.json, and list.json
  holding the one line [1]
When surface is called on each
Then m.schema.json gives exactly {"names": ["$defs/asset", "assets",
  "kind", "version"]}, t.schema.json gives {"names": ["$defs/o", "b",
  "c", "e", "i", "l", "n", "o", "s", "u"]}, and list.json gives
  {"names": []}
```
