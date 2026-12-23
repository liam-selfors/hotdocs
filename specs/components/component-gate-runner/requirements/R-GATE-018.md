# R-GATE-018

**R-GATE-018** — `main` MUST implement `--reverify-only` and
  `--all-stale` as `specs/architecture/generate-cli.md` says (`D451`):
  one `run_component_gates(..., reverify_only=True)` call per component,
  in order, every one made even after an earlier one is blocked, and
  exit `0` only when no result is `blocked`. For `--all-stale` it reads
  each `specs/components/*/component.md`'s frontmatter `id` with
  `yaml.safe_load`, never the directory name. Every usage error is
  detected before any `run_component_gates` call.
