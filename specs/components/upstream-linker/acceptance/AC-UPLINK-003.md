# AC-UPLINK-003

Covers: R-UPLINK-002
Kind: generated-test

```gherkin
Given a repo_root with no specs/ directory
When qualified_dependencies(repo_root) is called
Then it returns {}

Given specs/components/ holding four component.md files:
  b/component.md with frontmatter depends_on [comp-a, "up:comp-foo", "zz:comp-q"],
  a/component.md with frontmatter depends_on ["up:comp-foo", "Bad:thing"],
  c/component.md whose text is "# No frontmatter\n", and
  d/component.md whose frontmatter is "depends_on: up:comp-foo" (a
  string, not a list)
When qualified_dependencies(repo_root) is called
Then it returns exactly {"Bad:thing": ["specs/components/a/component.md"],
  "up:comp-foo": ["specs/components/a/component.md",
  "specs/components/b/component.md"],
  "zz:comp-q": ["specs/components/b/component.md"]}, and its keys are in
  that order
```
