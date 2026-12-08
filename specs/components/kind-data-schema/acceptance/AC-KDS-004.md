# AC-KDS-004

Covers: R-KDS-003
Kind: generated-test

`bad.json`, every line ending in `\n`:

```
{
  "type": ["string", "string"],
  "minLength": -1,
  "minItems": true,
  "minimum": "0",
  "pattern": "(",
  "enum": [1, 1.0],
  "anyOf": [{}],
  "additionalProperties": 0,
  "items": [],
  "properties": {"a": 1}
}
```

```gherkin
Given bad.json
When layout_errors is called on it
Then the result is exactly ["bad type at /", "bad minLength at /",
  "bad minItems at /", "bad minimum at /", "bad pattern at /",
  "bad enum at /", "bad anyOf at /", "bad additionalProperties at /",
  "bad items at /", "bad properties at /"]
```
