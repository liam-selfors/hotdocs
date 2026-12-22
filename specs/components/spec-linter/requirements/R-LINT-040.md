# R-LINT-040

**R-LINT-040** — For each component `component.md` whose frontmatter
  has a `context_interfaces` line (`D429`), the linter MUST report one
  `fail` finding, `file` that file and `line` that key's line, for each
  item (read as `R-LINT-034` reads `assets`) that is not the id of a
  component reachable through `depends_on` in two or more steps:
  `context interface '<item>' is not a transitive dependency`, or that
  is in its own `depends_on`:
  `context interface '<item>' is already a direct dependency`. A
  block-style list is `context_interfaces must be one line: [a, b]`. An item in its
  own `depends_on` gets only the second message, never both.
