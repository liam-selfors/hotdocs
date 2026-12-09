# AC-ASSEMBLE-025

Covers: R-ASSEMBLE-005
Kind: generated-test

```gherkin
Given a lint-clean synthetic corpus with components comp-foo and
  comp-bar (comp-bar depends_on [comp-foo]) and comp-other, and then
  comp-other's component.md gains a line in its Purpose citing `D1`,
  a hard-fail lint finding
When assemble("comp-bar", repo_root=repo_root, mode="cold") is called
Then it returns a bundle for comp-bar without raising

Given the same, but the citing line is in comp-foo's component.md
When assemble("comp-bar", repo_root=repo_root, mode="cold") is called
Then it raises PreconditionFailure whose message starts
  "corpus is not lint-clean: specs/components/foo/component.md:" and
  holds "R-LINT-024"
```
