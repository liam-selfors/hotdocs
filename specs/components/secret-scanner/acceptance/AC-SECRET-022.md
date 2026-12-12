# AC-SECRET-022

Covers: R-SECRET-015
Kind: generated-test

Each scenario builds a temporary `repo_root` that is not a git
checkout, with a stand-in `cache-manager` and no allowlist file, and
calls `scan(repo_root)`.

```gherkin
Given verification/foo/generated-test/test_x.py whose line 3 is
  H = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
When a full scan runs
Then flagged is false, matches is empty, and digests is exactly
  [{"rule_id": "Hex High Entropy String", "file":
  "verification/foo/generated-test/test_x.py", "line": 3}]

Given the same line in gen/foo/foo.py instead
When a full scan runs
Then flagged is true, digests is empty, and matches holds one entry
  with file "gen/foo/foo.py" and rule_id "Hex High Entropy String"

Given verification/foo/generated-test/test_y.py whose line 1 is
  K = "AKIAABCDEFGHIJKLMNOP"
When a full scan runs
Then flagged is true and digests is empty
```
