# R-PROVCHECK-015

**R-PROVCHECK-015** — A manifest is evidence only for the code and
  tests it was written with, and only while its two copies agree
  (`D449`). `check_provenance`'s result MUST carry `code_changes`. When
  `gen/<slug>/.provenance.json` exists and holds a `code_files` object,
  this lists, sorted, every path that is a key of only one of that
  object and `provenance-writer`'s `code_files(component_id, repo_root)`,
  or of both with different values, whatever the `reason`. Otherwise
  it is `[]`. When every other check would hit, `check_provenance` MUST
  still miss, with the first of these that applies, before
  `R-PROVCHECK-002`'s `llm-judge results not trusted`:

  1. `hash formula differs` when the manifest holds no `code_files`
     object. Such a manifest was written before records held their
     code (`R-PROVCHECK-012`).
  2. `code differs` when a path in `code_changes` starts with `gen/`.
  3. `tests differ` when `code_changes` is not empty.
  4. `records differ` when `verification/<slug>/.provenance.json` is
     missing or its bytes differ from `gen/<slug>/.provenance.json`'s
     (`R-PROV-010`).
