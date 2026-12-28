# R-ASSEMBLE-021

**R-ASSEMBLE-021** — `assemble` MUST set `SpecBundle.indirect_code` to a
  map from slug to hash with one entry for every component reached
  through `depends_on` in two or more steps, walking each reached
  component's own `depends_on`, other than the target and its direct
  `depends_on` components (`D462`). An upstream project's component
  (`R-ASSEMBLE-019`) is not walked and has no entry. Each value is
  `"sha256:"` plus the SHA-256 hex digest of the mode and a NUL byte,
  then, for each file under that component's code directory (`source_path`
  when sealed, else `gen/<slug>/`) in sorted order of repo-relative POSIX
  path, that path in UTF-8, a NUL byte, the file's raw bytes and a NUL
  byte, skipping exactly the files `R-ASSEMBLE-007` skips (a name starting with
  `.`, such as `.provenance.json`, or anything under `__pycache__`), so
  writing a manifest there changes no entry. A component
  with no code directory maps to the hash of the mode prefix alone. A
  `depends_on` cycle is walked once per component. A component reached only in two or more
  steps contributes to neither `spec_bundle_hash` nor any
  `spec_bundle_parts` value (`dependency_code` covers the direct
  `depends_on` components alone), so a change to its code changes only
  its `indirect_code` entry.
