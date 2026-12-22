# AC-GQE-019

Covers: R-GQE-004
Kind: generated-test

```gherkin
Given the fixture corpus of specs/architecture/graph-query-engine-fixture.md
  written under a temporary repo_root, with bar's component.md gaining
  the final lines "", "## Purpose", "", "Bar holds data." (Purpose its
  last section, the file ending in one newline)
When load_views runs and component_context is queried
Then comp-bar's purpose is "Bar holds data.\n"

Given instead bar's component.md gaining the final lines "",
  "## Purpose", "", "Bar holds data.", "", "## Scope", "", "None."
When load_views runs and component_context is queried
Then comp-bar's purpose is "Bar holds data.\n"
```
