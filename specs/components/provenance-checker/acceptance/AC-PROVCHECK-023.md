# AC-PROVCHECK-023

Covers: R-PROVCHECK-016
Kind: generated-test

Fixture, P and E: `testing.md`. comp-foo's component.md has
`depends_on: [comp-bar]`. The manifest has spec_bundle_hash H,
gate_versions {"verifier": "v@1"}, assets E and `depends_on`
["comp-bar"], written to both gen/foo/ and verification/foo/.
Both manifests have spec_bundle_parts null, and no call passes any.
repo_root is not a git repository: every call runs with
GIT_CEILING_DIRECTORIES set to its parent.

```gherkin
Given component.md changed to "depends_on: [comp-baz]"
When check_provenance("comp-foo", "H2", {"verifier": "v@1"}, repo_root)
  is called
Then reason is "depends_on changed" and notes is []

Given component.md changed to "depends_on: [comp-bar]" with an added
  "# Foo, reworded" line in its body
When the same call is made
Then reason is "spec_bundle_hash differs" and notes is []

Given the manifest's depends_on is ["comp-baz"], as a manifest written
  after the change and not yet committed has, and component.md has
  "depends_on: [comp-baz]" and reworded prose
When the same call is made
Then reason is "spec_bundle_hash differs" and notes is []
```
