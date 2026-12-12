# AC-LINT-051

Covers: R-LINT-039
Kind: generated-test

```gherkin
Given an otherwise lint-clean corpus where specs/architecture/loader.md
  holds a fenced block with info string "python shared=finder" ending
  on line 9, line 10 "Tested by: comp-foo", and comp-foo's
  interface/library.md names `specs/architecture/loader.md` on its
  Implements: line
When lint runs
Then no finding has rule R-LINT-039

Given the same, but line 10 is "Tested by: comp-bar" and comp-bar does
  not implement loader.md
When lint runs
Then exactly one finding has rule R-LINT-039, severity "fail", file
  "specs/architecture/loader.md", and a message holding
  "shared block finder: needs a Tested by line"

Given the same as the first, plus specs/architecture/other.md holding
  a block "python shared=finder" followed by "Tested by: comp-foo"
When lint runs
Then a finding with rule R-LINT-039 holds "name used twice"
```
