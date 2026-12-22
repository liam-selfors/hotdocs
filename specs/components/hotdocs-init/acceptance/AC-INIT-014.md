# AC-INIT-014

Covers: R-INIT-010
Kind: generated-test

```gherkin
Given a project directory where init has already run, whose hotdocs.toml
  [llm] table the fake load_config returns as {provider "claude-cli",
  model None, auth "login"}, an executable file named claude on
  env PATH, and a fake
  check_connection returning {ok true}
When run(["<dir>", "--check"], ...) is called
Then it prints "missing: a model" and "  fix: hotdocs init --check
  --model <name>, or set model in the [llm] table of hotdocs.toml",
  check_connection was never called, and it returns 3

When run(["<dir>", "--check", "--model", "m2"], ...) is called
Then it prints "connection ok", check_connection received provider
  "claude-cli", model "m2" and auth "login", and it returns 0

Given the same, but load_config returns model "m"
When run(["<dir>", "--check", "--model=m2"], ...) is called
Then check_connection received model "m2" and it returns 0
```
