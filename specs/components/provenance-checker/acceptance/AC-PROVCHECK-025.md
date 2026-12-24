# AC-PROVCHECK-025

Covers: R-PROVCHECK-012
Kind: generated-test

Fixture, P and E: `testing.md`. `repo_root` is also a git repository:
`git init -q`, then every git command run with `cwd=repo_root` as
`git -c user.name=t -c user.email=t@example.com -c commit.gpgsign=false ...`,
and each commit is `git add -A` then `git commit -q -m c`. comp-foo's component.md also has
`depends_on: [comp-bar]`, and gen/bar/bar.py holds "x = 1\n" and
gen/bar/.provenance.json "{}". The manifest has spec_bundle_hash H,
spec_bundle_parts null, no depends_on key, gate_versions
{"verifier": "v@1"}, drivers [] and assets E, written to both gen/foo/ and
verification/foo/. Every file planted is committed together as the
repository's root commit R, the manifests' last commit. A clone is made
with `git clone -q --depth <n> file://<repo_root> <clone>`, `<clone>`
outside `repo_root`. A clone deeper than the history is not shallow:
`git rev-parse --git-path shallow` names no file. A clone whose depth
just reaches the root commit lists the root as a boundary. comp-foo's depends_on is [comp-bar] in every commit
and working tree here, so it never differs from the one recorded at the
manifests' last commit and the reason is never `depends_on changed`
(`R-PROVCHECK-016`).

```gherkin
Given R, then a second commit appending the line "Reworded." to comp-foo's
  component.md, and a clone of depth 1, whose only commit, that second
  one, is a shallow boundary and so the manifests' last commit there
When check_provenance("comp-foo", "H2", {"verifier": "v@2"}, <clone>)
  is called
Then reason is "spec_bundle_hash differs"

Given the same two commits and a clone of depth 3, which is not
  shallow and in which the manifests' last commit is R
When the same call is made with that clone
Then reason is "spec_bundle_hash differs"

Given instead R, then a second commit adding only README.md, and a
  clone of depth 3, which is not shallow and in which the manifests'
  last commit is R
When the same call is made with that clone
Then reason is "hash formula differs"
```
