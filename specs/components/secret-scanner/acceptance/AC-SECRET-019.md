# AC-SECRET-019

Covers: R-SECRET-014
Kind: generated-test

```gherkin
Given a repo_root holding three files, each one line, the test
  building each quoted value by joining the two given halves (so this
  text holds no whole secret): verification/foo/t.py holding
  K = "<"AKIAABCD" + "EFGHIJKLMNOP">", gen/foo/g.py holding
  EMPTY = "<"4b825dc642cb6eb9a060" + "e54bf8d69288fbee4904">" (git's
  empty-tree hash, a public constant), and gen/foo/c.py holding
  C = "<"AKIAZZZZ" + "YYYYXXXXWWWW">"; and
  run = asset_runner("schemas/allowlist.schema.json")
When main(["propose", "--repo-root=<repo_root>"]) runs and its printed
  JSON is parsed with json.loads
Then run("validate", [<the parsed JSON>["allowlist"]]) is [], and the
  allowlist holds two entries, one with reason "planted-fixture" and
  one with reason "public-constant"
```
