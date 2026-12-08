# AC-KDS-012

Covers: R-KDS-008
Kind: generated-test

The calibration pair, on testing.md's `m.schema.json`. A suite is a
list of `(instance, expected)`, each run as
`run("validate", [instance])`. Strong:

1. `{"version": 2, "kind": "lib", "assets": [{"path": "a.js", "size": None}]}`, `[]`
2. `None`, `["/: expected object"]`
3. `{}`, `["/: missing version", "/: missing kind"]`
4. `{"version": 0, "kind": "app", "x": 1}`, `["/version: below 1", "/: unexpected x"]`
5. `{"version": None, "kind": "app"}`, `["/version: expected integer"]`
6. `{"version": 1, "kind": "app", "assets": None}`, `["/assets: expected array"]`
7. `{"version": 1, "kind": "app", "assets": [None, {"path": "", "x": 1}, {}, {"path": None}]}`,
   `["/assets/0: expected object", "/assets/1/path: shorter than 1", "/assets/1: unexpected x", "/assets/2: missing path", "/assets/3/path: expected string"]`

Weak: entries 1 to 6.

```gherkin
Given those fixtures
When, for each site of strength_sites(m.schema.json) in turn, a fresh
  copy of m.schema.json has apply_site applied and each suite is run on
  the copy through asset_runner, a site being killed when some call
  raises AssetError or returns a list != expected
Then there are 20 sites, each suite passes on m.schema.json unmutated,
  the strong suite kills 20 of 20 (100%, at or above the 80% bar), and
  the weak suite kills exactly 14 of 20 (70%, below it): the survivors
  are "/properties/assets: items removed",
  "/$defs/asset: type widened to null",
  "/$defs/asset: additionalProperties set to true",
  "/$defs/asset: required path removed",
  "/$defs/asset/properties/path: type widened to null" and
  "/$defs/asset/properties/path: minLength removed"
```
