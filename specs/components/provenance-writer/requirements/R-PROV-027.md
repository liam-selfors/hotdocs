# R-PROV-027

**R-PROV-027** — Every manifest `write_provenance` writes MUST have
  `indirect_code` and `testing_hash`: `ProvenanceInputs.indirect_code`
  and `ProvenanceInputs.testing_hash` copied unchanged, or `null` when
  that field is absent or `null` (`D462`, `D465`). Neither is computed
  here.
