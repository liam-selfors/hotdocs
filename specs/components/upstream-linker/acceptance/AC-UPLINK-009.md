# AC-UPLINK-009

Covers: R-UPLINK-006
Kind: generated-test

No process is needed where nothing is declared, and configuration
problems are findings, never exceptions.

```gherkin
Given write_project(repo_root, "[]", None) (`testing.md`), with a lock
  but no built environment
When check(repo_root) is called
Then it returns []

Given write_project(repo_root, "[]", 'upstream = "x"\n')
When check(repo_root) is called
Then it returns exactly [{"file": "hotdocs.toml",
  "message": "hotdocs.toml: upstream must be a list of [[upstream]] tables"}]

Given write_project(repo_root, '["up:comp-foo", "Bad:thing", "zz:comp-q"]', None)
  and no lock
When check(repo_root) is called
Then it returns exactly, in this order,
  [{"file": "specs/components/app/component.md", "message": "Bad:thing is not <upstream>:comp-<slug>"},
   {"file": "specs/components/app/component.md", "message": "up:comp-foo: hotdocs.toml declares no upstream up"},
   {"file": "specs/components/app/component.md", "message": "zz:comp-q: hotdocs.toml declares no upstream zz"}]

Given write_project(repo_root, "[]", None), no lock, and an empty
  directory repo_root / "gen" / "old--thing"
When check(repo_root) is called
Then it returns exactly [{"file": "gen/old--thing", "message": "run hotdocs upstream sync"}]

Given write_project(repo_root, "[up:comp-foo]", TOML_UP) with a lock
  but no built environment
When check(repo_root) is called
Then it returns exactly, in this order,
  [{"file": "hotdocs.toml", "message": "python environment not built: run hotdocs upstream sync"},
   {"file": "gen/up--foo/up__foo.py", "message": "run hotdocs upstream sync"}]
```
