# AC-PROV-031

Covers: R-PROV-026
Kind: generated-test

```gherkin
Given specs/components/foo/component.md whose frontmatter has
  "depends_on: [comp-zed, comp-bar, comp-zed]"
When write_provenance("comp-foo", inputs, repo_root) is called with
  the minimal valid inputs of provenance-writer-fixtures.md's Required
  inputs
Then both written manifests have depends_on ["comp-bar", "comp-zed"]

Given a component.md with no depends_on line
When write_provenance is called the same way
Then both have depends_on []
```
