# AC-PROVCHECK-024

Covers: R-PROVCHECK-016
Kind: generated-test

Fixture, P and E: `testing.md`. `repo_root` is also a git repository:
`git init -q`, then every git command run with `cwd=repo_root` as
`git -c user.name=t -c user.email=t@example.com -c commit.gpgsign=false ...`,
and each commit is `git add -A` then `git commit -q -m c`. Both manifests have spec_bundle_parts null, and no call passes any. comp-foo's
component.md has `depends_on: [comp-bar]`; the manifest has
spec_bundle_hash H, gate_versions {"verifier": "v@1"}, assets E and no
`depends_on` key, in gen/foo/ and verification/foo/, all committed.

```gherkin
Given component.md's frontmatter then changed, in the working tree
  only, to "depends_on: [comp-baz]"
When check_provenance("comp-foo", "H2", {"verifier": "v@1"}, repo_root)
  is called
Then reason is "depends_on changed" and notes is []

Given instead both manifests modified in the working tree (their
  "generated_at" changed, not committed) and component.md's body
  reworded in the working tree, its frontmatter still
  "depends_on: [comp-bar]"
When the same call is made
Then reason is "spec_bundle_hash differs" and notes is
  ["couldn't compare depends_on: manifest not committed"]

Given instead a history whose last commit of the manifests is one in
  which component.md did not exist, and component.md then written,
  uncommitted, with "depends_on: [comp-bar]" and reworded prose
When the same call is made
Then reason is "spec_bundle_hash differs" and notes is
  ["couldn't compare depends_on: spec not available at <C>"], <C> the
  first 8 hex digits of that commit

Given the same files in a repo_root that is not a git repository, the
  call made with GIT_CEILING_DIRECTORIES set to its parent
When the same call is made
Then reason is "spec_bundle_hash differs" and notes is
  ["couldn't compare depends_on: not a git repository"]
```
