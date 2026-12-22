# AC-LINT-017

Covers: R-LINT-017
Kind: generated-test

```gherkin
Given a file under interface/guarantees/ named G-FOO-001.md whose own
  heading says G-FOO-002
When hotdocs lint runs against it
Then the report contains a fail-severity finding for rule R-LINT-017

Given testing.md's clean corpus plus, under
  specs/components/foo/interface/guarantees/, README.md, notes.txt and
  old/G-FOO-009.md, each holding "# Notes" and one line of prose without
  an RFC 2119 keyword
When lint(None, repo_root) runs
Then no finding has rule_id "R-LINT-017"
```
