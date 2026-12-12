# AC-ASSEMBLE-026

Covers: R-ASSEMBLE-018
Kind: generated-test

```gherkin
Given a lint-clean synthetic corpus with comp-low, comp-mid
  (depends_on [comp-low]) and comp-top (depends_on [comp-mid],
  context_interfaces [comp-low]), where comp-low's interface/library.md
  holds the line "Returns `low_word`.", and comp-top has AC-TOP-001
When assemble_criterion("comp-top", "AC-TOP-001", repo_root) is called
Then its dependency_interfaces has keys comp-mid then comp-low, in that
  order, and comp-low's entry holds "Returns `low_word`."

When assemble("comp-top", repo_root=repo_root, mode="cold") is called
Then its dependency_interfaces has no comp-low entry
```
