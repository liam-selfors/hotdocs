# AC-KDS-008

Covers: R-KDS-007
Kind: generated-test

```gherkin
Given testing.md's t.schema.json and run = asset_runner(<its path>)
When run("validate", [instance]) is called with each instance below
Then {"n": 1, "i": 1, "b": True} and {"n": 0.5, "i": -3, "b": False,
  "zz": True} each give []
And {"n": True} gives ["/n: expected number"], {"i": 1.0} gives
  ["/i: expected integer"], {"i": True} gives ["/i: expected integer"],
  {"b": 1} gives ["/b: expected boolean"], {"s": 5} gives
  ["/s: expected string"], [] gives ["/: expected object"], and
  {"l": ["a", 3, None]} gives ["/l/1: expected string or null"]
And {"zz": 1} gives ["/zz: expected boolean"], {"a/b": 1} gives
  ["/a~1b: expected boolean"], and {"a~b": 1} gives
  ["/a~0b: expected boolean"]
```
