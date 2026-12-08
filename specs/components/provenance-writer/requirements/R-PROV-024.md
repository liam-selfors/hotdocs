# R-PROV-024

**R-PROV-024** — The declared asset `schemas/manifest.schema.json` MUST
  be the JSON Schema `interface/assets/manifest.schema.json.md` states,
  place by place, and nothing more, so it accepts exactly the shape
  `interface/data/provenancemanifest.md` gives (`D406`). Every manifest
  `write_provenance` writes, read back with `json.loads`, MUST validate
  against it with no error.
