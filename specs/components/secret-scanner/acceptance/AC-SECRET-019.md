# AC-SECRET-019

Covers: R-SECRET-014
Kind: generated-test

```gherkin
Given AC-SECRET-017's first repository (a planted AWS key in
  verification/foo/t.py, a hex constant in gen/foo/g.py, an AWS key in
  gen/foo/c.py), built as that criterion builds it, and
  run = asset_runner("schemas/allowlist.schema.json")
When main(["propose", "--repo-root=<repo_root>"]) runs and its printed
  JSON is parsed with json.loads
Then run("validate", [<the parsed JSON>["allowlist"]]) is [], and the
  allowlist holds two entries, one with each reason
```
