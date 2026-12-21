# AC-INIT-013

Covers: R-INIT-009
Kind: generated-test

U is {"name": "dmt-2", "distribution": "biform-dmt"}.

```gherkin
Given run = asset_runner("schemas/hotdocs-toml.schema.json")
When run("validate", [instance]) is called for each instance below
Then it returns exactly the list given:
  {"upstream": [U]} -> []; {"upstream": []} -> []
  {"upstream": U} -> ["/upstream: expected array"]
  {"upstream": [None]} -> ["/upstream/0: expected object"]
  {"upstream": [U, {}]} -> ["/upstream/1: missing name",
    "/upstream/1: missing distribution"]
  {"upstream": [{"name": None, "distribution": None}]} ->
    ["/upstream/0/name: expected string",
    "/upstream/0/distribution: expected string"]
  {"upstream": [U plus "path": "x"]} -> ["/upstream/0: unexpected path"]
  {"upstream": [U with name "a--b"]} -> [r"/upstream/0/name: does not
    match ^[a-z][a-z0-9]*(-[a-z0-9]+)*$"]
  {"upstream": [U with distribution " "]} ->
    [r"/upstream/0/distribution: does not match \S"]
```
