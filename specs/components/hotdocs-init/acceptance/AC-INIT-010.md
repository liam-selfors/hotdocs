# AC-INIT-010

Covers: R-INIT-009
Kind: generated-test

L is {"provider": "claude-cli", "model": "m", "timeout_seconds": 300,
"auth": "key"}; T is {"llm": L, "generate": {"max_attempts": 1, "mode":
"agentic"}}; "L with k: v" replaces or adds key k, and T with llm L' is
{"llm": L'}.

```gherkin
Given run = asset_runner("schemas/hotdocs-toml.schema.json")
When run("validate", [instance]) is called for each instance below
Then it returns exactly the list given:
  T -> []; {} -> []
  {"llm": {"provider": "ollama", "model": "m", "base_url":
    "http://localhost:11434", "api_key_env": "MY_VAR"}} -> []
  None -> ["/: expected object"]
  {"llm": None, "generate": None} -> ["/llm: expected object",
    "/generate: expected object"]
  T plus "verify": {} -> ["/: unexpected verify"]
  {"llm": {}} -> ["/llm: missing provider"]
  {"llm": {"provider": "claude-cli", "auth": "login"}} -> []
  {"llm": <every key of L, plus base_url and api_key_env, None>} with
    keys in the order provider, model, base_url, api_key_env,
    timeout_seconds, auth -> ["/llm/provider: expected string",
    "/llm/model: expected string", "/llm/base_url: expected string",
    "/llm/api_key_env: expected string", "/llm/timeout_seconds: expected
    integer", "/llm/auth: expected string"]
  T with llm L plus "api_key": "x" -> ["/llm: unexpected api_key"]
  T with llm L with provider "azure" -> ['/llm/provider: not allowed: "azure"']
  T with llm L with model "  " -> [r"/llm/model: does not match \S"]
  T with llm L with base_url "ftp://x" -> ["/llm/base_url: does not
    match ^($|https?://)"]
  T with llm L with api_key_env "1X" -> ["/llm/api_key_env: does not
    match ^([A-Za-z_][A-Za-z0-9_]*)?$"]
  T with llm L with timeout_seconds 299 -> ["/llm/timeout_seconds: below 300"]
  T with llm L with auth "token" -> ['/llm/auth: not allowed: "token"']
```
