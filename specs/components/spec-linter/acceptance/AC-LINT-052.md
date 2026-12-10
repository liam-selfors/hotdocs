# AC-LINT-052

Covers: R-LINT-040
Kind: generated-test

```gherkin
Given an otherwise lint-clean corpus with comp-low, comp-mid
  (depends_on [comp-low]), comp-other, and comp-top (depends_on
  [comp-mid]) whose component.md has the line
  "context_interfaces: [comp-low]"
When lint runs
Then no finding has rule R-LINT-040

Given the same, but the line is "context_interfaces: [comp-other, comp-mid]"
When lint runs
Then exactly two findings have rule R-LINT-040, file comp-top's
  component.md, messages "context interface 'comp-other' is not a
  transitive dependency" and "context interface 'comp-mid' is already a
  direct dependency"
```
