# AC-INIT-009

Covers: R-INIT-009
Kind: generated-test

```gherkin
Given a fake tool root whose fake save_config writes as testing.md says,
  and run = asset_runner("schemas/hotdocs-toml.schema.json")
When init runs, in a new directory each time, with each of
  ["--provider", "openai-compatible", "--model", "m", "--base-url",
   "http://localhost:8000/v1", "--api-key-env", "MY_VAR", "--no-test"],
  ["--provider", "claude-cli", "--model", "sonnet", "--auth", "key",
   "--no-test"], and
  ["--provider", "openai", "--model", "gpt-6-astra", "--no-test"]
Then each run writes <dir>/hotdocs.toml, and
  run("validate", [tomllib.loads(<its text>)]) is [] for each
```
