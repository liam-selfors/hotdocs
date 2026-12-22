# AC-UPLINK-001

Covers: R-UPLINK-001
Kind: generated-test

```gherkin
Given a repo_root with no hotdocs.toml
When load_upstreams(repo_root) is called
Then it returns []

Given hotdocs.toml holding '[llm]\nprovider = "claude-cli"\nmodel = "m"\n'
When load_upstreams(repo_root) is called
Then it returns []

Given hotdocs.toml holding TOML_UP (`testing.md`) followed by
  '\n[[upstream]]\nname = "other-one"\ndistribution = "Other.Dist"\n'
When load_upstreams(repo_root) is called
Then it returns exactly [{"name": "up", "distribution": "upfoo"},
  {"name": "other-one", "distribution": "Other.Dist"}]
```
