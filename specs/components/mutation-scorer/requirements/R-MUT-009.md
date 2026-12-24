# R-MUT-009

**R-MUT-009** — `score` MUST build the sandbox as `mutation-runs.md`'s
  "The sandbox" states (`D458`): a copy of the repo, never a link into it,
  one per job, so no mutant can change a file under `repo_root`, and
  run mutants on up to `HOTDOCS_MUTATION_JOBS` jobs, default `2`, or
  one when the component's `component.md` frontmatter has
  `mutation_jobs: 1` (`D457`, "Parallel jobs"). Results are the same
  for any number of jobs. Every run's `TMPDIR`, `TMP` and `TEMP` MUST be
  `mutation-runs.md`'s fresh directory for that run, removed when it
  ends, and a mutant's run that passes its "cap on what a run writes"
  MUST be ended and the mutant killed (`D458`).
