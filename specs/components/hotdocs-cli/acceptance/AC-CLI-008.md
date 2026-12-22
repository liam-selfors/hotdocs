# AC-CLI-008

Covers: R-CLI-001
Kind: generated-test

The `upstream sync` row (`D415`).

```gherkin
Given a project with a fake gen/upstream-linker/upstream_linker.py whose
  main records its tokens and returns 3
When run(["upstream", "sync"], cwd=<project>) is called
Then the fake was called once with exactly
  ["upstream", "sync", "--repo-root=<project>"] (strip 0 keeps the verb
  words), and run returns 3

When run(["help"], cwd=<project>) is called
Then the printed verb list holds "upstream sync" with its summary
  "write upstream shims and build the environment"
```
