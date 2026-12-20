# R-LINT-003

**R-LINT-003** — The linter MUST resolve every `depends_on`, `realizes`, and
  `uses_var` entry against the corpus and fail on any entry that does not
  resolve to an existing, non-`deprecated` spec id. A `depends_on`
  entry containing `:` names an upstream project's component (`D415`):
  it is never resolved against the corpus and gets no finding here,
  whatever `reference_edges` returns for it; `R-LINT-041` checks it.
