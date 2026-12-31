# AC-ASSEMBLE-035

Covers: R-ASSEMBLE-022
Kind: generated-test

A committed test stays current across a hotdocs upgrade: the header below
is the one hotdocs 0.1.0a9 wrote for this corpus. The corpus is
`testing.md`'s basic one exactly as `write_fixture(repo_root,
component_files("foo"))` writes it, so `specs/glossary.md` ends with one
newline, which `CriterionBundle.glossary` does not hold.

```gherkin
Given that corpus
When criterion_headers("comp-foo", repo_root) is called
Then it returns exactly {"AC-FOO-001":
  "# hotdocs-criterion: sha256:568f6888bbc524eec7f681dbdf360ca321c6e9bbd9e6a722cee1872371b97acd"}

Given the same corpus with the one newline that ends specs/glossary.md
  removed from the file
When criterion_headers("comp-foo", repo_root) is called
Then it returns that same dict
```
