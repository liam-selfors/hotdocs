# `hotdocs.toml`

The configuration file a project commits at its root, as `tomllib`
parses it into a dict. `init` writes it only through `save_config`. Its
shape is stated by the components that read it, `llm-endpoint`
(`R-ENDPOINT-007`, the `[llm]` table) and `component-gate-runner`
(`R-GATE-010`, the `[generate]` table), and gathered here:

```toml
[llm]
provider = "openai"            # required
model = "gpt-6-astra"          # required
base_url = "https://api.openai.com/v1"  # optional
api_key_env = "OPENAI_API_KEY" # optional
timeout_seconds = 600          # optional
auth = "login"                 # optional

[generate]
max_attempts = 3               # optional
mode = "single"                # optional
```

- The file holds at most the tables `llm` and `generate`, both optional,
  and nothing else at the top level.
- `[llm]`: `provider` and `model` are required; no other key is allowed.
  `provider` is one of `claude-cli`, `anthropic`, `openai`,
  `openai-compatible`, `gemini`, `ollama`; `model` is a string with a
  non-space character; `base_url` is `""` or starts with `http://` or
  `https://`; `api_key_env` is `""` or a variable name (letters, digits,
  `_`, not starting with a digit); `timeout_seconds` an integer, never a
  boolean, of at least `300`; `auth` `login` or `key`.
- `[generate]`: no key required, no other key allowed; `max_attempts` an
  integer, never a boolean, of at least `1`; `mode` `single` or
  `agentic`.
- TOML has no null, so no value is ever null.

Rules joining two keys stay `R-ENDPOINT-007`'s and are not part of this
shape: `claude-cli` takes no `base_url` or `api_key_env`, only
`claude-cli` takes `auth`, and `openai-compatible` needs a `base_url`.
`schemas/hotdocs-toml.schema.json` states this shape
(`interface/assets/hotdocs-toml.schema.json.md`).
