# AC-KDS-010

Covers: R-KDS-007
Kind: generated-test

```gherkin
Given testing.md's t.schema.json and run = asset_runner(<its path>)
When run("validate", [instance]) is called with each instance below
Then {"o": {"x": 1}} gives ["/o: missing z", "/o: missing y",
  "/o: unexpected x"], {"o": {"y": 1, "z": 2}} gives [], and
  {"l": ["a"]} gives ["/l: fewer than 2 items"]
And {"n": "1", "s": "", "l": [1]} gives exactly
  ["/n: expected number", "/s: shorter than 2",
  "/s: does not match ^[a-z]+$", "/l: fewer than 2 items",
  "/l/0: expected string or null"]
```
