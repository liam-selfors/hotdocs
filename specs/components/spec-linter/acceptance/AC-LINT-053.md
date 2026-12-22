# AC-LINT-053

Covers: R-LINT-041
Kind: generated-test

The stand-in is `<repo_root>/gen/upstream-linker/upstream_linker.py`,
defining `check(repo_root)`, which appends `repr(repo_root)` and a
newline to a log file outside `repo_root` (its path written into the
stand-in's source) and returns the list the scenario gives.

```gherkin
Given testing.md's clean corpus and a stand-in whose check returns
  [{"file": "hotdocs.toml", "message": "upstream up: upfoo is not installed in the python environment"},
   {"file": "gen/up--foo/up__foo.py", "message": "run hotdocs upstream sync"}]
When lint(None, repo_root) is called
Then the report's findings with rule_id "R-LINT-041" are exactly two,
  in that order, each with severity "fail" and line 1, the first with
  file "hotdocs.toml" and that message, the second with file
  "gen/up--foo/up__foo.py" and message "run hotdocs upstream sync"; the
  report has no other finding; hard_failures is 2
And the log holds exactly one line, which starts "PosixPath(" or
  "WindowsPath("

Given the clean corpus and a stand-in whose check returns []
When lint(None, repo_root) is called
Then the report has no findings and the log holds one line
```
