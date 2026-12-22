# AC-UPLINK-005

Covers: R-UPLINK-004
Kind: generated-test

```gherkin
Given the upstream environment (`testing.md`)
When resolve(repo_root) is called
Then it returns exactly {"up": {"distribution": "upfoo", "version": "1.2",
  "root": up.resolve()}}, and its "root" is a pathlib.Path

Given a repo_root with no hotdocs.toml and a lock but no environment
When resolve(repo_root) is called
Then it returns {} (no upstream, so the environment is never needed)

Given the upstream environment with hotdocs.toml naming, before "up",
  a second upstream name "zed" with distribution "upfoo"
When resolve(repo_root) is called
Then list(result) == ["zed", "up"] and both roots are up.resolve()
```
