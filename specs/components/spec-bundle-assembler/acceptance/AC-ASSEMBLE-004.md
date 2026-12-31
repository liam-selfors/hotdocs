# AC-ASSEMBLE-004

Covers: R-ASSEMBLE-004
Kind: generated-test

The corpus is `testing.md`'s basic one (`foo`), with `specs/glossary.md`
holding exactly `"\n# Glossary\n\n- **Foo** — a  test term.\n\n- **Bar** — another.\n\n"`
(two spaces between "a" and "test").

```gherkin
Given that corpus
When assemble("comp-foo", repo_root) and
  assemble_criterion("comp-foo", "AC-FOO-001", repo_root) are called
Then each result's glossary field equals
  "# Glossary\n\n- **Foo** — a  test term.\n\n- **Bar** — another."
```
