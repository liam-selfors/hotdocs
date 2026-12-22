# R-TRACK-020

**R-TRACK-020** — `check_readiness` MUST take the keyword argument
  `rerun`, a list of capability ids or `None` (`D444`). Each capability it
  names is checked even when no component in scope realizes it, once
  however often it is named, unless the scope is unknown
  (`R-TRACK-009`'s `precondition_error`). For it, in place of
  `R-TRACK-010`'s steps, `run_capability_gates(capability_id, repo_root,
  model, seed, llm_backend, rerun=True)` is called and
  `check_capability_provenance` is not, whether or not
  `rerun_on_env_drift` is true; the result is judged and reported as a
  result of `R-TRACK-010`'s last step: a report whose `overall` is not
  `"pass"` adds `<id>: capability scenarios failed: <ids>`, the ids of its
  `"fail"` scenarios joined by `, `. `run_capability_gates` is never
  passed `rerun` for any other capability.

  `main` MUST accept `--rerun=<P-id>`, repeatable, and pass its values as
  that list. After every other usage check, these are usage errors, exit
  `2`, with `check_readiness` not called:

  - no `--model`: `--rerun needs --model`;
  - an id that no `specs/components/*/component.md` under the repo root
    names in its `realizes`: `no component realizes <id>`.
