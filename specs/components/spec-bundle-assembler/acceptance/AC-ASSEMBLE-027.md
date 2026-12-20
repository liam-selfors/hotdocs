# AC-ASSEMBLE-027

Covers: R-ASSEMBLE-007
Kind: generated-test

```gherkin
Given the library's test fixture with a dependent comp-baz
When assemble("comp-foo") runs before and after each of these edits,
  each alone: the line "And nothing else." is appended to one `.md`
  file under comp-foo's acceptance/; a new file
  specs/components/foo/acceptance/AC-FOO-099.md is written, a copy of
  another file there with every "AC-FOO-001" replaced by "AC-FOO-099"
Then each edit changes spec_bundle_hash and spec_bundle_parts["spec"],
  and leaves spec_bundle_parts["dependency_code"] and the bundle's
  spec, interface and constraints texts unchanged

When assemble("comp-baz") runs before and after the line
  "And nothing else." is appended to one `.md` file under comp-foo's
  acceptance/
Then spec_bundle_hash is unchanged: a dependency's criteria are not
  hashed
```
