# AC-LINT-056

Covers: R-LINT-035
Kind: generated-test

```gherkin
Given testing.md's clean corpus plus its one-warn edit and its one-fail
  edit
When main(["--repo-root=<repo_root>"]) runs
Then it returns 1, and stdout has one line per finding of
  lint(None, repo_root), in that order, each exactly
  "<file>:<line>: <severity> <rule_id>: <message>", and then the last
  line "<h> hard failure(s), <w> warning(s), <s> skipped" with the
  report's three counts

Given the same corpus
When main runs with "--format=json" added
Then stdout is exactly json.dumps(report.to_json(), indent=2) and a
  newline, for report = lint(None, repo_root)
```
