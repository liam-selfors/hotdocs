# AC-LINT-055

Covers: R-LINT-007
Kind: generated-test

```gherkin
Given testing.md's clean corpus plus the file
  specs/components/foo/requirements/zz-R-FOO-001.md, a copy of
  R-FOO-001.md's text
When lint(None, repo_root) runs
Then at least one fail finding has rule_id "R-LINT-007" and file
  "specs/components/foo/requirements/zz-R-FOO-001.md"

Given the clean corpus plus specs/components/foo/requirements/README.md
  holding "# Notes" and one line of prose
When lint(None, repo_root) runs
Then the report has no findings at all: a README.md is not a requirement
```
