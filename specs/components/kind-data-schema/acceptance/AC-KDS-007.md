# AC-KDS-007

Covers: R-KDS-006
Kind: generated-test

```gherkin
Given testing.md's m.schema.json and t.schema.json, run_m =
  asset_runner(<m's path>) and run_t = asset_runner(<t's path>)
When each call below is made
Then run_m("validate", [{"version": "x"}]) == ["/: missing kind",
  "/version: expected integer"], run_t("validate", [{"y": 1}, "o"]) ==
  ["/: missing z"], and run_t("validate", [{"x": 1}, "o"]) ==
  ["/: missing z", "/: missing y", "/: unexpected x"]
And run_t("validate", [{}, "p"]) raises AssetError "no definition p",
  run_t("check", [{}]) raises AssetError "no entry check", and
  run_t("validate", []) and run_t("validate", [{}, 1]) each raise
  AssetError "validate takes [instance] or [instance, definition]"
And after m.schema.json is rewritten to "[1]\n", run_m("validate",
  [{}]) raises AssetError "invalid layout: schema must be an object"
  and run_m("check", []) raises AssetError "no entry check"; after it
  is rewritten to "{\"type\": \"string\"}\n", run_m("validate", [3])
  == ["/: expected string"]
```
