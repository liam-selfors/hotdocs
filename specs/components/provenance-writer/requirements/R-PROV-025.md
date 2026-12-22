# R-PROV-025

**R-PROV-025** — `code_files(component_id, repo_root)` MUST return a
  dict mapping the repo-relative posix path of every file under
  `<repo_root>/gen/<slug>/` and
  `<repo_root>/verification/<slug>/generated-test/`, recursively, to
  `"sha256:"` plus the lowercase hex SHA-256 of its bytes, its keys in
  sorted order (`D449`). It skips every directory named `__pycache__`
  and every file or directory whose name starts with `.`, so neither
  copy of the manifest is included. A missing directory adds nothing.
  It writes nothing. Every manifest `write_provenance` writes MUST have
  `code_files` equal to `code_files(component_id, repo_root)` taken just
  before it writes the two copies.
