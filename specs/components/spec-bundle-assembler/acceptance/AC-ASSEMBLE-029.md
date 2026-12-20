# AC-ASSEMBLE-029

Covers: R-ASSEMBLE-019
Kind: generated-test

What makes a dependent stale. Each edit is made alone, on a fresh
upstream fixture (`testing.md`), with `assemble("comp-app", repo_root)`
called before and after.

```gherkin
Given up's specs/components/foo/interface/library.md with "foo(x: int)"
  changed to "foo(y: int)"
When assemble("comp-app", repo_root) is called again
Then spec_bundle_hash and spec_bundle_parts["spec"] change and
  spec_bundle_parts["dependency_code"] does not

Given up / "gen" / "foo" / "foo.py" with "2 * x" changed to "x + x"
When assemble("comp-app", repo_root) is called again
Then spec_bundle_hash and spec_bundle_parts["dependency_code"] change
  and spec_bundle_parts["spec"] does not

Given up's specs/components/foo/requirements/R-FOO-001.md with "2 * x"
  changed to "3 * x"
When assemble("comp-app", repo_root) is called again
Then spec_bundle_hash does not change

Given a new file repo_root / "gen" / "up--foo" / "up__foo.py" holding "x = 1\n"
When assemble("comp-app", repo_root) is called again
Then spec_bundle_hash does not change (the shim is not hashed)

Given the whole directory up copied to tmp_path / "elsewhere" / "up2"
  and the stand-in rewritten to return that directory as "root"
When assemble("comp-app", repo_root) is called again
Then spec_bundle_hash does not change (paths are relative to the tool
  root)
```
