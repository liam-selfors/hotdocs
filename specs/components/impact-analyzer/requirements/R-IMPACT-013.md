# R-IMPACT-013

**R-IMPACT-013** — Upstream components (`D415`). A `depends_on` entry
  containing `:` is a qualified id, `<name>:comp-<slug>`, naming a
  component of another hotdocs project. A list item in frontmatter may
  be written in single or double quotes, which are no part of the id:
  `["up:comp-foo"]` lists `up:comp-foo`. It is an external leaf: it is
  no component of the corpus, never appears in `impacted`, and no file
  is read for it. A changed id that contains `:` MUST add no entry of
  its own and MUST include every component whose `depends_on` lists
  exactly that id, with reason `transitive-interface` and `via` that
  qualified id, since any change in the installed upstream component
  reaches its dependents' bundles. A component also named in the
  changed ids stays `direct`. In `interface/data/BlastRadiusReport.md`'s
  order, a changed qualified id is taken with the changed components,
  in id order; a changed component whose interface files are unchanged
  adds no `transitive-interface` entry (`R-IMPACT-003`), so a dependent
  of both is `via` the qualified id. A qualified id no component lists
  includes nothing.
