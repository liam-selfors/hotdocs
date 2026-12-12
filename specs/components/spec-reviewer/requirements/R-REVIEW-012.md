# R-REVIEW-012

**R-REVIEW-012** — `open_contradictions(component_id, repo_root)` MUST
  return the `contradiction` gaps that kept verdicts record for the
  component's criteria as they now read (`D430`), as a list of
  `{"criterion_id", "missing"}` in criterion order, then gap order. For
  each criterion under `specs/components/<slug>/acceptance/`, it builds
  the bundle and the prompt exactly as `check` does and reads
  `<repo_root>/.hotdocs/spec-check/<criterion_id>.json`; a verdict counts
  only when its `prompt_sha256` equals the digest of that prompt, from
  any model. It makes no `complete` call, runs no lint, and writes
  nothing. A criterion whose bundle cannot be built, or whose file is
  missing or unreadable, adds nothing.
