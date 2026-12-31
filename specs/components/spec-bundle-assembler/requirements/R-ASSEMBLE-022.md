# R-ASSEMBLE-022

**R-ASSEMBLE-022** — `assemble` MUST set `SpecBundle.testing_hash` to
  `"sha256:"` plus the SHA-256 hex digest of the target's `testing.md`
  path `specs/components/<slug>/testing.md` in UTF-8, a NUL byte, its
  raw bytes and a NUL byte, then the same for each path on its `Uses:`
  line in the order given (`specs/architecture/test-reuse.md`). A
  component without `testing.md` has the digest of the empty stream.
  It is never part of `spec_bundle_hash` (`D465`).

  `criterion_headers(component_id, repo_root)` MUST return a `dict`
  mapping each criterion id of the target whose file holds a line that,
  stripped, is `Kind: generated-test`, to the header line
  `# hotdocs-criterion: sha256:<hex>` that test-reuse.md's "The
  criterion header" gives for `assemble_criterion(component_id, <id>,
  repo_root)`, every entry equal to it, built from one load of the
  corpus and one lint for the whole call. It raises what
  `assemble_criterion` raises.

  A header MUST come out the same as earlier versions of hotdocs wrote
  it for the same files, or every committed test would read as stale
  after an upgrade. So in a `CriterionBundle`, `criterion_text` and
  `requirement_text` are the whole text of the criterion's and the
  covered requirement's file, without frontmatter, stripped;
  `interface` is built as `SpecBundle.interface` is; `glossary` is the
  text of `specs/glossary.md`, stripped, so the newline that ends the
  file is not part of it; and `testing` is `""` for a component with no
  `testing.md`, fixture, asset kind or test driver.
