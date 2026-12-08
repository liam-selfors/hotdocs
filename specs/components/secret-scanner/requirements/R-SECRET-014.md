# R-SECRET-014

**R-SECRET-014** — The declared asset `schemas/allowlist.schema.json`
  MUST be the JSON Schema `interface/assets/allowlist.schema.json.md`
  states, place by place, and nothing more, so it accepts exactly the
  shape `interface/data/Allowlist.md` gives, each field alone (`D406`).
  Every allowlist `propose` returns, as `main(["propose", ...])` prints
  it, MUST validate against it with no error.
