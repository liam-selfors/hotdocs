# AC-CLI-010

Covers: R-CLI-003
Kind: generated-test

"The forwarded tokens" are the fake's recorded argv, as in `AC-CLI-003`.
The project holds a fake component for each of the `verify`, `assist` and
`generate` rows, and a fake llm-endpoint whose load_config returns {provider "claude-cli",
model None, base_url None, api_key_env None, timeout_seconds None}.

```gherkin
Given that project
When run(["verify"]) and run(["assist", "--changed=R-X-1"]) are called
Then each forwarded token list is the component's usual tokens followed
  by "--repo-root=<project>" only, each returns the fake's 7, and
  nothing was written to stderr

Given that project
When run(["generate", "comp-x"]) is called
Then the forwarded tokens are ["generate", "comp-x",
  "--repo-root=<project>"], it returns 7, and stderr is exactly the line
  "hotdocs: no model: pass --model=<provider>:<model>, or set model in the [llm] table of hotdocs.toml"

Given that project
When run(["generate", "--reverify-only", "--all-stale"]) and
  run(["generate", "comp-x", "--reverify-only"]) are called
Then each forwarded token list is the given tokens followed by
  "--repo-root=<project>" only, each returns 7, and nothing was written
  to stderr

Given that project, but its load_config returns {provider "claude-cli",
  model "sonnet", base_url None, api_key_env None, timeout_seconds None}
When run(["generate", "--reverify-only", "--all-stale"]) is called
Then the forwarded tokens are ["generate", "--reverify-only",
  "--all-stale", "--repo-root=<project>", "--model=claude-cli:sonnet"]
  and nothing was written to stderr

Given that project
When run(["generate", "comp-x", "--model=claude-cli:opus"]) is called
Then the forwarded tokens are ["generate", "comp-x",
  "--model=claude-cli:opus", "--repo-root=<project>"] and nothing was
  written to stderr
```
