# AC-REVIEW-015

Covers: R-REVIEW-013
Kind: generated-test

```gherkin
Given a lint-clean synthetic corpus whose component foo has the file
  specs/components/foo/interface/data/Row.md holding
  "# `Row`\n\n```json\n{\"row_id\": 1, \"note\": null}\n```\n\n`row_id` is never `None`; `note` is `nullable`, an `int` or `str`.\n"
  and whose only criterion AC-FOO-001 mentions row_id and nowhere the
  words note, Row or nullable
When check(["comp-foo"], repo_root) is called with no model
Then findings holds, after any other finding, exactly the uncovered
  findings with criterion_id "comp-foo" and tokens "Row", "note" and
  "nullable", in that order
And the first of them has message
  "`Row` is in comp-foo's interface but no criterion names it"
And no finding has token "row_id", "None", "int" or "str"

Given the same corpus with AC-FOO-001 also mentioning "note", "Row" and
  "nullable"
When check(["comp-foo"], repo_root) is called with no model
Then no finding has kind "uncovered"

Given the first corpus
When main(["comp-foo", "--repo-root=<repo_root>"]) is called
Then it returns 0 and prints the line
  "comp-foo: uncovered: `nullable` is in comp-foo's interface but no criterion names it"
And main(["comp-foo", "--strict", "--repo-root=<repo_root>"]) returns 1
```
