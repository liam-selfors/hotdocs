# Asset `schemas/hotdocs-toml.schema.json`

Kind `data-schema` (`specs/architecture/asset-kind-data-schema.md`): the
JSON Schema of a parsed `hotdocs.toml`, stating exactly the shape
`interface/data/HotdocsToml.md` gives; that document stays the source of
truth. Its surface (no `$defs`):

```
generate
llm
```

The schema, place by place; each object has `additionalProperties`
`false`, `required` only where given, in the order given, and no keyword
but those named appears:

- `/`: `type` `object`, properties `llm`, `generate`, none required.
- `llm`: `type` `object`, required `provider`, `model`; properties:
  - `provider`: `type` `string`, `enum` `["claude-cli", "anthropic",
    "openai", "openai-compatible", "gemini", "ollama"]`;
  - `model`: `type` `string`, `pattern` `\S`;
  - `base_url`: `type` `string`, `pattern` `^($|https?://)`;
  - `api_key_env`: `type` `string`, `pattern` `^([A-Za-z_][A-Za-z0-9_]*)?$`;
  - `timeout_seconds`: `type` `integer`, `minimum` `300`;
  - `auth`: `type` `string`, `enum` `["login", "key"]`.
- `generate`: `type` `object`, nothing required; properties
  `max_attempts` (`type` `integer`, `minimum` `1`) and `mode` (`type`
  `string`, `enum` `["single", "agentic"]`).

Tests read the schema only through
`run = asset_runner("schemas/hotdocs-toml.schema.json")`.
