# AC-SECRET-021

Covers: R-SECRET-001
Kind: generated-test

Each scenario builds a temporary `repo_root`, with a stand-in
`cache-manager` and no allowlist file, and calls `scan(repo_root)`.

```gherkin
Given repo_root is a git checkout (git init, then git add and commit
  of gen/foo/config.py) where gen/foo/config.py holds the line
  K = "AKIAABCDEFGHIJKLMNOP", the same line is in e2e/x.py and in
  notes/new.py, .gitignore holds the line "e2e/", and notes/new.py is
  neither committed nor ignored
When a full scan runs
Then the matches' files are exactly "gen/foo/config.py" and
  "notes/new.py"

Given repo_root is not a git checkout, gen/foo/config.py holds that
  line, and env/pyvenv.cfg and env/lib/site.py also hold it
When a full scan runs
Then the matches' files are exactly "gen/foo/config.py"
```
