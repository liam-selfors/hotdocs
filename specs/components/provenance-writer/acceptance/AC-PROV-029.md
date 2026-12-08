# AC-PROV-029

Covers: R-PROV-024
Kind: generated-test

M, S and D are testing.md's.

```gherkin
Given run = asset_runner("schemas/manifest.schema.json")
When run("validate", [instance]) is called for each instance below
Then it returns exactly the list given:
  M with assets: [None] -> ["/assets/0: expected object"]
  M with assets: [{}] -> ["/assets/0: missing <k>" for each of S's six
    keys, in S's order]
  M with assets: [S with every value None] -> ["/assets/0/kind: expected
    string", "/assets/0/path: expected string", "/assets/0/adapter_sha256:
    expected string", "/assets/0/versions: expected object"]
  M with assets: [S plus "x": 1] -> ["/assets/0: unexpected x"]
  M with assets: [S with versions {"python": None}] ->
    ["/assets/0/versions/python: expected string"]
  M with drivers: [None] -> ["/drivers/0: expected object"]
  M with drivers: [{}] -> ["/drivers/0: missing <k>" for each of D's five
    keys, in D's order]
  M with drivers: [D with every value None] -> ["/drivers/0/name: expected
    string", "/drivers/0/adapter_sha256: expected string",
    "/drivers/0/versions: expected object"]
  M with drivers: [D plus "x": 1] -> ["/drivers/0: unexpected x"]
  M with drivers: [D with versions {"node": None}] ->
    ["/drivers/0/versions/node: expected string"]
```
