# Architecture

The only place the component decomposition itself is declared and changed.
Splitting or merging components is a distinct, heavier, explicitly-reviewed
operation that goes through here — never an ordinary component spec edit.

See `SPEC_GUIDELINES.md` §3.2.

- **`pipeline-decomposition.md`** — the hotdocs pipeline tool's own
  component decomposition and dependency graph. Its "finding" section
  keeps the history of a tension it documented rather than patched
  (`merge-orchestrator`'s fan-out, resolved by `D14`, `D76` and finally
  `D87`, which removed that component).
- **`step-phrase-grammar.md`** — the fixed Given/When/Then step grammar
  every `compiled`-kind acceptance criterion is written against, and that
  `criterion-compiler` implements. A breaking change to every `compiled`
  criterion in the corpus, the same governance weight as splitting a
  component.
- **`graph-query-engine.md`** — the DuckDB-based engine that queries the
  corpus's `depends_on`/`realizes`/`uses_var`/`depends_on_guarantees`/
  `covers` graph: the decomposition rationale and adoption history only.
  The shared views' definitions and SQL live in the `graph-query-engine`
  component (`D13`), and they read frontmatter with PyYAML rather than
  DuckDB's `yaml` extension (`D414`).
