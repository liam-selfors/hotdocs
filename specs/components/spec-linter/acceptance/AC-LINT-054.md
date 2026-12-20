# AC-LINT-054

Covers: R-LINT-003
Kind: generated-test

The stand-in of `AC-LINT-053`, its `check` returning `[]`.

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
