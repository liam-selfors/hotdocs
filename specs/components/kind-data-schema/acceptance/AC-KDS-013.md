# AC-KDS-013

Covers: R-KDS-009
Kind: generated-test

```gherkin
Given fresh copies of testing.md's fixtures
When apply_site is called with each {"description": ...} below
Then two.schema.json with "/: anyOf option 0 removed" holds exactly
  {"description": "none", "type": "null"}
And k.schema.json with "/items/anyOf/0: type loses integer" holds
  exactly {"type": "array", "minItems": 1, "items": {"anyOf": [{"type":
  "string", "maximum": 9, "pattern": "^a"}, {"const": None}, {"enum":
  [True]}]}}, and with "/items: anyOf option 1 removed" holds exactly
  {"type": "array", "minItems": 1, "items": {"anyOf": [{"type":
  ["string", "integer"], "maximum": 9, "pattern": "^a"}, {"enum":
  [True]}]}}
And m.schema.json with "/: property version removed" holds the
  original schema with "version" gone from "properties" and
  "required" == ["kind"], every other key in its place
And apply_site(<k.schema.json>, {"description": "/: maximum removed"})
  raises ValueError and leaves the file's bytes unchanged
```
