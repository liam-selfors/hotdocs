# AC-CLI-009

Covers: R-CLI-003
Kind: generated-test

"The forwarded tokens" are the fake's recorded argv, as in `AC-CLI-003`.
C is {provider "claude-cli", model "sonnet", base_url None, api_key_env
None, timeout_seconds None}.

```gherkin
Given a project whose fake llm-endpoint load_config returns C
When run(["verify", "--model", "--format=json"]) and
  run(["generate", "comp-x", "--model"]) are called
Then the forwarded tokens are ["verify", "--format=json",
  "--repo-root=<project>", "--model=claude-cli:sonnet"] and
  ["generate", "comp-x", "--repo-root=<project>",
  "--model=claude-cli:sonnet"], and stderr of the first call holds
  "hotdocs: using model claude-cli:sonnet from hotdocs.toml (pass --no-model to skip)"

Given load_config returns None, then C with model None
When run(["verify", "--model", "--format=json"]) is called for each
Then each returns 2, the first stderr line is exactly
  "usage error: --model has no value, and hotdocs.toml sets no model",
  and no component was called

Given load_config returns C
When run(["verify", "--model=--repo-root=/x"]), run(["verify",
  "--model="]) and run(["verify", "--model", "-x"]) are called
Then each returns 2, the first stderr lines are exactly
  "usage error: --model needs a model id, not '--repo-root=/x'",
  "usage error: --model needs a model id, not ''" and
  "usage error: --model needs a model id, not '-x'", and no component
  was called

Given load_config returns C
When run(["lint", "--model"]) is called
Then the forwarded tokens are ["--model", "--repo-root=<project>"]
```
