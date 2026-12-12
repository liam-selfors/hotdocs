# R-ASSEMBLE-018

**R-ASSEMBLE-018** — Context interfaces (`D429`). A component's
  `component.md` frontmatter MAY have a one-line `context_interfaces`
  list of component ids, read as `R-ASSEMBLE-016` reads `assets`. Each
  names a component that is a transitive but not a direct dependency,
  whose interface the target's criteria need because behavior reaches
  them through a direct dependency. `assemble_criterion` MUST add, after
  the entries for the target's own `depends_on`, one
  `dependency_interfaces` entry per listed id, in list order, built
  exactly as a direct dependency's entry (`R-ASSEMBLE-009`,
  `R-ASSEMBLE-013`). `assemble`'s `SpecBundle` never holds them: the
  generator calls only direct dependencies.
