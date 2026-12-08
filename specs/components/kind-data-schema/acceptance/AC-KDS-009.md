# AC-KDS-009

Covers: R-KDS-007
Kind: generated-test

```gherkin
Given testing.md's t.schema.json and run = asset_runner(<its path>)
When run("validate", [instance]) is called with each instance below
Then {"n": 2} gives ["/n: above 1"], {"n": -0.5} gives ["/n: below 0"],
  {"s": "A"} gives ["/s: shorter than 2", "/s: does not match ^[a-z]+$"],
  {"s": "xA"} gives ["/s: does not match ^[a-z]+$"], and {"s": "ok"}
  gives []
And {"e": 1.0} and {"e": None} each give [], {"e": True} gives
  ["/e: not allowed: true"], and {"e": "y"} gives
  ["/e: not allowed: \"y\""]
And {"c": {"k": [1, 2]}} and {"c": {"k": [1.0, 2]}} each give [], and
  {"c": {"k": [2, 1]}} gives ["/c: not allowed: {\"k\": [2, 1]}"]
And {"u": "a"} and {"u": 7} each give [], and {"u": 3} and
  {"u": None} each give ["/u: matches no option"]
```
