# AC-UPLINK-006

Covers: R-UPLINK-004
Kind: generated-test

Each case starts from the upstream environment (`testing.md`), changes
one thing, and expects `resolve(repo_root)` to raise `UpstreamError`
with exactly the message shown; `R` is `str(up.resolve())`.

```gherkin
Given hotdocs.toml's distribution changed to "nothere"
When resolve(repo_root) is called
Then it raises UpstreamError with "upstream up: nothere is not installed in the python environment"

Given entry_points.txt rewritten as "[console_scripts]\nx = upfoo_entry:tool_root\n"
When resolve(repo_root) is called
Then it raises UpstreamError with "upstream up: upfoo declares no hotdocs.projects entry point"

Given entry_points.txt rewritten as
  "[hotdocs.projects]\nup = upfoo_entry:tool_root\nup2 = upfoo_entry:tool_root\n"
When resolve(repo_root) is called
Then it raises UpstreamError with "upstream up: upfoo declares 2 hotdocs.projects entry points"

Given upfoo_entry.py rewritten as
  "def tool_root():\n    raise RuntimeError('boom')\n"
When resolve(repo_root) is called
Then it raises UpstreamError with "upstream up: upfoo's hotdocs.projects entry point failed: RuntimeError: boom"

Given the directory up / "gen" removed
When resolve(repo_root) is called
Then it raises UpstreamError with "upstream up: tool root " + R + " has no gen/"

Given the directory up / "specs" removed, gen/ present
When resolve(repo_root) is called
Then it raises UpstreamError with "upstream up: tool root " + R + " has no specs/"

Given env / "bin" / "python" replaced by an executable script holding
  "#!/bin/sh\necho broken >&2\nexit 7\n"
When resolve(repo_root) is called
Then it raises UpstreamError with "upstream lookup failed: broken"
```
