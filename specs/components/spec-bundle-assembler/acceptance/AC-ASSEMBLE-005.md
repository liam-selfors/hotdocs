# AC-ASSEMBLE-005

Covers: R-ASSEMBLE-005
Kind: generated-test

```gherkin
Given a corpus with a hard-fail-severity spec-linter finding in the
  target component's own component.md
When assemble runs for that component
Then assembly fails with a precondition-failure result, not a partial bundle

Given the same corpus
When assemble_criterion runs for one of that component's criteria
Then it raises PreconditionFailure too, and returns no bundle
```
