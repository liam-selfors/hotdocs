# `hotdocs.toml`

The configuration file a project commits at its root, as `tomllib`
parses it into a dict. `init` writes it only through `save_config`. Its
shape is stated by the components that read it, `llm-endpoint`
(`R-ENDPOINT-007`, the `[llm]` table), `component-gate-runner`
(`R-GATE-010`, the `[generate]` table) and `upstream-linker`
(`specs/architecture/upstream-projects.md`, the `[[upstream]]` tables),
and gathered here:

```toml
[llm]
provider = "openai"            # required
model = "gpt-6-astra"          # optional: the default model
base_url = "https://api.openai.com/v1"  # optional
api_key_env = "OPENAI_API_KEY" # optional
timeout_seconds = 600          # optional
auth = "login"                 # optional

[generate]
max_attempts = 3               # optional
mode = "single"                # optional

[[upstream]]                   # any number
name = "dmt"                   # required
distribution = "biform-dmt"    # required
```

- The file holds at most the tables `llm` and `generate` and the array of
  tables `upstream`, all optional, and nothing else at the top level.
- `[llm]`: `provider` is required and the others are optional (a project
  may name its model on each run instead, `D441`); no other key is
  allowed.
  `provider` is one of `claude-cli`, `anthropic`, `openai`,
  `openai-compatible`, `gemini`, `ollama`; `model` is a string with a
  non-space character; `base_url` is `""` or starts with `http://` or
  `https://`; `api_key_env` is `""` or a variable name (letters, digits,
  `_`, not starting with a digit); `timeout_seconds` an integer, never a
  boolean, of at least `300`; `auth` `login` or `key`.
- `[generate]`: no key required, no other key allowed; `max_attempts` an
  integer, never a boolean, of at least `1`; `mode` `single` or
  `agentic`.
- Each `[[upstream]]`: `name` and `distribution` are required, no other
  key allowed; `name` is lowercase words of letters and digits, the first
  starting with a letter, joined by single hyphens; `distribution` is a
  string with a non-space character.
- TOML has no null, so no value is ever null.

Rules joining two keys stay `R-ENDPOINT-007`'s and
`upstream-projects.md`'s and are not part of this shape: `claude-cli` takes no `base_url` or `api_key_env`, only
`claude-cli` takes `auth`, and `openai-compatible` needs a `base_url`;
upstream names are unique and never `hotdocs`.
`schemas/hotdocs-toml.schema.json` states this shape
(`interface/assets/hotdocs-toml.schema.json.md`).
