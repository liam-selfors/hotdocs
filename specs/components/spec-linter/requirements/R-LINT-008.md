# R-LINT-008

**R-LINT-008** — The linter MUST fail any `R-id` with zero covering
  acceptance criteria (forward traceability), `file` that requirement's
  file and `line` `1`. A `README.md` under `requirements/` is not a
  requirement, though `uncovered_requirements` returns a row for it with
  an empty id: a row whose id is no `component-requirement` document of
  `load_corpus` MUST be ignored, neither reported nor raised on.
