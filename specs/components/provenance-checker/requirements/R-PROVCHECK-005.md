# R-PROVCHECK-005

**R-PROVCHECK-005** — `current_provenance_key(component_id, repo_root)`
  MUST return a `ProvenanceKey` whose `spec_bundle_hash` and
  `spec_bundle_parts` are exactly `spec-bundle-assembler`'s cold-mode
  bundle's for that component,
  and whose `gate_versions` maps exactly `compiler`, `generated_test`,
  `verifier`, `license_scanner`, `secret_scanner` and `generator` to the
  values `interface/library.md` names, unchanged but for `generator`,
  which is `generator`'s `GATE_VERSION`, `+`, and its `PROMPT_VERSION`,
  whose `assets` is `R-PROVCHECK-009`'s, and whose `indirect_code`
  and `testing_hash` are that bundle's (`D462`, `D465`); `check_provenance`
  never reads them. It MUST NOT run any scan,
  generation, or verification, and MUST NOT write anything. A
  dependency that cannot be loaded, or an exception from
  `assemble`, propagates to the caller unchanged — never a guessed or
  empty key, which would make every check a miss without saying why
  (`D163`).
