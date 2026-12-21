# AC-ENDPOINT-017

Covers: R-ENDPOINT-007
Kind: generated-test

```gherkin
Given a hotdocs.toml whose [llm] table holds only provider "claude-cli",
  auth "login" and timeout_seconds 900
When load_config(<its path>) is called
Then it returns provider "claude-cli", model None, auth "login",
  timeout_seconds 900, base_url None and api_key_env None

Given that returned dict as config
When resolve_provider("some-model", config) is called
Then it returns provider "claude-cli", model "some-model", auth "login"
  and timeout_seconds 900

Given the same table plus model "", and the same table plus model 5
When load_config is called on each
Then each raises ValueError whose message contains "model"
```
