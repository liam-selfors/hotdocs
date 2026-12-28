# AC-PROVCHECK-022

Covers: R-PROVCHECK-012
Kind: generated-test

Fixture, P and E: `testing.md`. `repo_root` is also a git repository:
`git init -q`, then every git command run with `cwd=repo_root` as
`git -c user.name=t -c user.email=t@example.com -c commit.gpgsign=false ...`,
and each commit is `git add -A` then `git commit -q -m c`. comp-foo's component.md also has
`depends_on: [comp-bar]`, and gen/bar/bar.py holds "x = 1\n" and
gen/bar/.provenance.json "{}". The manifest has spec_bundle_hash H, no
spec_bundle_parts, depends_on ["comp-bar"], gate_versions
{"verifier": "v@1"} and assets E,
written to both gen/foo/ and verification/foo/. Every file planted is
committed together.

```gherkin
Given that committed repo
When check_provenance("comp-foo", "H2", {"verifier": "v@2"}, repo_root)
  is called
Then reason is "hash formula differs"

Given gen/bar/.provenance.json changed to "{\"a\": 1}" and committed
When the same call is made
Then reason is "hash formula differs"

Given instead gen/bar/bar.py changed to "x = 2\n" and committed
When the same call is made
Then reason is "spec_bundle_hash differs"
```
