# AC-SECRET-020

Covers: R-SECRET-014
Kind: generated-test

H is "sha1:" + "0" * 40; E is {"file": "verification/foo/t.py", "type":
"AWS Access Key", "hashed_secret": H, "reason": "public-constant"}; L is
{"version": 1, "entries": [E]}; F is the file pattern of
interface/assets/allowlist.schema.json.md; "X with k: v" replaces key k.

```gherkin
Given run = asset_runner("schemas/allowlist.schema.json")
When run("validate", [instance]) is called for each instance below
Then it returns exactly the list given:
  L -> []
  L with entries: [E with reason: "planted-fixture"] -> []
  None -> ["/: expected object"]
  {} -> ["/: missing version", "/: missing entries"]
  {"version": None, "entries": None} -> ["/version: expected integer",
    "/entries: expected array"]
  L with version: 2 -> ["/version: not allowed: 2"]
  L with version: True -> ["/version: expected integer"]
  L plus "extra": 1 -> ["/: unexpected extra"]
  L with entries: [None] -> ["/entries/0: expected object"]
  L with entries: [{}] -> ["/entries/0: missing file", "/entries/0:
    missing type", "/entries/0: missing hashed_secret", "/entries/0:
    missing reason"]
  L with entries: [E with every value None] -> ["/entries/0/file: expected
    string", "/entries/0/type: expected string",
    "/entries/0/hashed_secret: expected string", "/entries/0/reason:
    expected string"]
  L with entries: [E plus "x": 1] -> ["/entries/0: unexpected x"]
  L with entries: [E with file: "../x.py"], then "/etc/x", then
    "a/../b.py", then "v/*.py" -> each ["/entries/0/file: does not match "
    + F]
  L with entries: [E with hashed_secret: "0" * 40] ->
    ["/entries/0/hashed_secret: does not match ^sha1:[0-9a-f]{40}$"]
  L with entries: [E with reason: "other"] -> ['/entries/0/reason: not
    allowed: "other"']
```
