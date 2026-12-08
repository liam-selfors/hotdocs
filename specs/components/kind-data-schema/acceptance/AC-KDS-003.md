# AC-KDS-003

Covers: R-KDS-003
Kind: generated-test

`unsup.json`, every line ending in `\n`:

```
{
  "type": "object",
  "format": "date",
  "properties": {"a": {"oneOf": [], "type": "text"}},
  "required": ["a", "b"],
  "items": {"$defs": {}}
}
```

`refs.json`, every line ending in `\n`:

```
{
  "$id": "x",
  "properties": {
    "a": {"$ref": "#/$defs/x"},
    "b": {"$ref": "#/$defs/d", "type": "string"},
    "c": {"$ref": "defs/d"},
    "d": {"$ref": "#/$defs/d", "description": "ok"}
  },
  "$defs": {"d": {"title": 5, "$comment": "c", "type": "nul"}}
}
```

`cyc.json`, every line ending in `\n`:

```
{
  "$defs": {
    "a": {"$ref": "#/$defs/b"},
    "b": {"anyOf": [{"$ref": "#/$defs/a"}, {"type": "null"}]},
    "c": {"items": {"$ref": "#/$defs/c"}}
  }
}
```

```gherkin
Given those files
When layout_errors is called on each
Then unsup.json gives exactly ["unsupported keyword format at /",
  "unsupported keyword oneOf at /properties/a",
  "bad type at /properties/a", "bad required at /",
  "unsupported keyword $defs at /items"]
And refs.json gives exactly ["unresolved #/$defs/x at /properties/a",
  "bad $ref at /properties/b", "bad $ref at /properties/c",
  "bad type at /$defs/d"]
And cyc.json gives exactly ["ref cycle at /$defs/a",
  "ref cycle at /$defs/b"]
```
