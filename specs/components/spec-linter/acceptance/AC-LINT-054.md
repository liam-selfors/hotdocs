# AC-LINT-054

Covers: R-LINT-003
Kind: generated-test

The stand-in, used in both scenarios, is
`<repo_root>/gen/upstream-linker/upstream_linker.py` holding exactly
`"def check(repo_root):\n    return []\n"`; `lint` loads it in place of
the real module.

```gherkin
Given testing.md's clean corpus with comp-foo's frontmatter line
  changed to 'depends_on: ["up:comp-thing"]', and the stand-in
When lint(None, repo_root) is called
Then the report has no finding with rule_id "R-LINT-003" and
  hard_failures is 0: a qualified id is not resolved against the corpus

Given the same corpus with the line 'depends_on: ["up:comp-thing", comp-nope]'
When lint(None, repo_root) is called
Then exactly one finding has rule_id "R-LINT-003", and its message
  names comp-nope and not up:comp-thing
```
