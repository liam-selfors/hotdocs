# R-INIT-009

**R-INIT-009** — The declared asset `schemas/hotdocs-toml.schema.json`
  MUST be the JSON Schema `interface/assets/hotdocs-toml.schema.json.md`
  states, place by place, and nothing more, so it accepts exactly the
  shape `interface/data/HotdocsToml.md` gives (`D406`). Every
  `hotdocs.toml` `init` has written through `save_config`, parsed with
  `tomllib`, MUST validate against it with no error: `init` passes
  `save_config` only values that shape allows.
