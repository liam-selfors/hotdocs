# R-GATE-014

**R-GATE-014** — `run_component_gates` MUST take `allow_gaps`, a bool,
  default `False` (`D430`). On a non-sealed miss, after `R-GATE-012`'s
  deletions and before any other call, it calls `spec-reviewer`'s
  `open_contradictions(component_id, repo_root)`. When that returns a
  non-empty list and `allow_gaps` is false, the result is `blocked`
  with `block_reason` `"spec_contradiction"` and `contradictions` that
  list, and nothing else is called: no re-verification, generation,
  scan or write. With `allow_gaps` true, or an empty list, or when the
  call raises, it goes on as before, with `contradictions` the list
  (`[]` when it raised). `main` takes `--allow-gaps`, which takes no
  value (`specs/architecture/generate-cli.md`).
