# AC-ASSEMBLE-030

Covers: R-ASSEMBLE-019
Kind: generated-test

```gherkin
Given the library's upstream fixture (`testing.md`) with the stand-in's
  resolve rewritten to raise
  UpstreamError("upstream up: upfoo is not installed in the python environment")
When assemble("comp-app", repo_root) is called
Then it raises PreconditionFailure whose str is exactly
  "upstream up: upfoo is not installed in the python environment"

Given the fixture with the stand-in's resolve returning {}
When assemble("comp-app", repo_root) is called
Then it raises PreconditionFailure whose str is exactly
  "up:comp-foo: hotdocs.toml declares no upstream up"

Given the fixture with comp-app's depends_on changed to '["up:comp-gone"]'
When assemble("comp-app", repo_root) is called
Then it raises PreconditionFailure whose str is exactly
  "up:comp-gone: upstream up has no component comp-gone"
```
