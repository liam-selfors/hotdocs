# R-REVIEW-013

**R-REVIEW-013** — After the `invisible_reference` findings, `check`
  MUST report the interface facts of each component no criterion names
  (`D432`), with no model. The components are those `R-REVIEW-008`
  names, in the same order. A component's facts are read from every
  `.md` file under `<repo_root>/specs/components/<slug>/interface/data/`
  and `.../interface/assets/`, in sorted order of their paths relative to
  `repo_root`, each file's facts in order of first position: every token
  of an inline code span, by `R-REVIEW-003`'s rule, and every
  double-quoted name directly followed, after optional spaces, by `:`
  inside a fenced code block. A fact that is a Python keyword or a name
  in Python's `builtins` module is skipped. For each distinct fact that
  is a substring of none of the component's `acceptance/*.md` files,
  `check` reports one finding whose `criterion_id` is the component's
  id, whose `kind` is `uncovered`, whose `token` is the fact, and whose
  `message` is
  `` `<fact>` is in <component_id>'s interface but no criterion names it``.
  The findings are advisory: they never change the exit code without
  `--strict`, and never stop `generate`.
