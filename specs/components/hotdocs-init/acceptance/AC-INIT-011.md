# AC-INIT-011

Covers: R-INIT-009
Kind: generated-test

```gherkin
Given run = asset_runner("schemas/hotdocs-toml.schema.json")
When run("validate", [instance]) is called for each instance below
Then it returns exactly the list given:
  {"generate": {"max_attempts": 1, "mode": "agentic"}} -> []
  {"generate": {"max_attempts": None, "mode": None}} ->
    ["/generate/max_attempts: expected integer", "/generate/mode:
    expected string"]
  {"generate": {"max_attempts": 0}} -> ["/generate/max_attempts: below 1"]
  {"generate": {"mode": "fast"}} -> ['/generate/mode: not allowed: "fast"']
  {"generate": {"x": 1}} -> ["/generate: unexpected x"]
```
