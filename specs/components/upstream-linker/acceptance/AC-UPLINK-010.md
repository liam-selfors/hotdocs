# AC-UPLINK-010

Covers: R-UPLINK-006
Kind: generated-test

`SHIM` is `"gen/up--foo/up__foo.py"` and `APP` is
`"specs/components/app/component.md"`.

```gherkin
Given the upstream environment (`testing.md`), no shim written
When check(repo_root) is called
Then it returns exactly [{"file": SHIM, "message": "run hotdocs upstream sync"}]
And no file under repo_root / "gen" exists (check writes nothing)

Given repo_root / SHIM holding shim_source("up", "upfoo", "foo")
When check(repo_root) is called
Then it returns []

Given one character appended to that shim file
When check(repo_root) is called
Then it returns exactly [{"file": SHIM, "message": "run hotdocs upstream sync"}]

Given the correct shim again, and the app's depends_on changed to
  "[up:comp-foo, up:comp-gone]"
When check(repo_root) is called
Then it returns exactly, in this order,
  [{"file": APP, "message": "up:comp-gone: upfoo 1.2 has no component comp-gone"},
   {"file": "gen/up--gone/up__gone.py", "message": "run hotdocs upstream sync"}]

Given depends_on "[up:comp-foo]" again, the correct shim, and a project
  component specs/components/foo/component.md holding
  "---\nid: comp-foo\ndepends_on: []\n---\n"
When check(repo_root) is called
Then it returns exactly [{"file": "specs/components/foo/component.md",
  "message": "component slug 'foo' is also a component of upstream up"}]

Given that project component removed, and up's
  specs/components/foo/component.md rewritten with id comp-other
When check(repo_root) is called
Then it returns exactly [{"file": APP,
  "message": "up:comp-foo: upfoo 1.2 has no component comp-foo"}]
```
