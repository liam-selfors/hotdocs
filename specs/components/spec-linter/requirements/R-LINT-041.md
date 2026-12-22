# R-LINT-041

**R-LINT-041** — Upstream projects (`D415`). `lint` MUST call
  `upstream-linker`'s `check(repo_root)` once, with `repo_root` as a
  `Path`, the module `upstream_linker` loaded as `interface/library.md`
  says, and MUST report every finding it returns, in the order
  returned and after `R-LINT-033`'s, as a `fail` finding with `rule_id`
  `R-LINT-041`, `line` `1`, and the returned finding's `file` and
  `message` unchanged. They are limited to `paths` the same way as the
  linter's own findings. The linter decides nothing about upstreams
  itself: an undeclared or unresolved qualified id, a project component
  whose slug an upstream also has, and a shim that is missing, stale or
  left over are all `check`'s findings.
