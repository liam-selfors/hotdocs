# AC-GQE-018

Covers: R-GQE-001
Kind: generated-test

```gherkin
Given the fixture corpus of specs/architecture/graph-query-engine-fixture.md
  written under a temporary repo_root, plus a file README.md holding
  "# Notes", a blank line and "Covers: R-FOO-001" in each of
  specs/components/foo/requirements/, specs/components/foo/acceptance/
  and specs/components/foo/interface/guarantees/
When load_views runs and nodes is queried
Then it has 2 requirement, 1 acceptance and 1 guarantee rows, and no
  row's id is "" or null

Given the fixture corpus plus specs/components/foo/requirements/notes.md
  holding "# Notes"
When load_views runs and nodes is queried
Then it has 3 requirement rows, one of them with id ""
```
