# AC-VERIFY-038

Covers: R-VERIFY-004
Kind: generated-test

The fixture component `comp-foo` has a `component.md` that is not sealed
and no criterion (its `acceptance/` is an empty directory);
`specs/components/foo/interface/library.md` holds one fenced block opened
by three backticks alone holding the lines `run(a, b)`, `build(x, *,
root=None)` and `Helper.go(self, n)`.

```gherkin
Given gen/foo/foo.py defining run(a, b), build(x, *, root=None) and a
  class Helper with go(self, n)
When verify runs on comp-foo
Then interface_drift is false and interface_drift_findings is []

Given gen/foo/foo.py defining run(a, b, *, repo_root=".") and a class
  Helper with go(self, n), and no build
When verify runs on comp-foo
Then interface_drift is true, overall is "fail" and
  interface_drift_findings is exactly
  ["run(a, b) is documented, but gen/foo/foo.py defines run(a, b, repo_root)",
  "build(x, root) is documented, but gen/foo/foo.py does not define it"]

Given gen/foo/foo.py holding only "import no_such_module_xyz"
When verify runs on comp-foo
Then interface_drift_findings is exactly
  ["gen/foo/foo.py could not be loaded: ModuleNotFoundError"]

Given the second fixture, and specs/components/foo/interface/cli.md also
  documenting run(a, b) in a bare fenced block
When main(["comp-foo", "--repo-root=<repo_root>"]) runs
Then it returns 1 and prints the line "  interface drift: run(a, b) is
  documented, but gen/foo/foo.py defines run(a, b, repo_root)" exactly
  once
```
