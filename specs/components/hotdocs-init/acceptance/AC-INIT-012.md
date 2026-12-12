# AC-INIT-012

Covers: R-INIT-010
Kind: generated-test

```gherkin
Given a project directory where init has already run, whose hotdocs.toml
  [llm] table the fake load_config returns as {provider "claude-cli",
  model "m", auth "login"}, claude on env PATH, and a fake
  check_connection returning {ok true}
When run(["<dir>", "--check"], ...) is called
Then it prints "connection ok", check_connection received provider
  "claude-cli", model "m" and auth "login", input_fn was never called,
  save_config was never called, no file under <dir> changed, nothing
  printed starts with "hotdocs lint", and it returns 0

Given the same, but check_connection returns {ok false, error
  {category "auth", message "claude command failed (auth)"}}
When run(["<dir>", "--check"], ...) is called
Then it prints "connection failed: auth: claude command failed (auth)"
  and returns 3

Given the same, but the fake load_config returns None
When run(["<dir>", "--check"], ...) is called
Then it prints "missing: a model provider" and "  fix: hotdocs init
  --reconfigure", check_connection was never called, and it returns 3

Given a directory with no .hotdocs-tool.json
When run(["<dir>", "--check"], ...) is called
Then stderr holds "not an initialised project: <dir>", no file was
  created in <dir>, and it returns 1

When run(["<dir>", "--check", "--example"], ...) is called
Then it returns 2
```
