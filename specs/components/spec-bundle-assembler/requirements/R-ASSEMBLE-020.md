# R-ASSEMBLE-020

**R-ASSEMBLE-020** — Shared fixtures (`D452`,
  `specs/architecture/test-reuse.md`). A component's fixtures are the
  `*.py` files directly in
  `<repo_root>/specs/components/<slug>/acceptance/fixtures/`, read from
  disk as text, by sorted file name, none when the directory is absent.
  `assemble_criterion` MUST set `CriterionBundle.fixtures` to each
  fixture's name (its file name without `.py`) mapped to its text, and
  append to `testing`, after every other section, one
  `"\n## Fixture: hotdocs_fixtures." + name + "\n\nImport it; never copy it.\n\n" + text`
  per fixture. `assemble` MUST NOT include any fixture's text in any
  `SpecBundle` field, so the generator never sees one, yet both
  functions' `spec_bundle_hash` covers every fixture file, in the `spec`
  part and never in `dependency_code` (`R-ASSEMBLE-007`), so editing,
  adding or removing a fixture changes `spec` alone.
