# R-TRACK-018

**R-TRACK-018** — `check_readiness` MUST take the keyword argument
  `rerun_on_env_drift`, default `False` (`D437`). When it is true, a
  non-sealed component whose `check_provenance` misses with `reason`
  exactly `environment differs` is run again in the environment
  `check_readiness` runs in, by these calls in this order:

  1. `verifier-orchestrator`'s `verify(component_id, repo_root)`, with
     no judge and no test author, so the committed tests run and no
     model is called;
  2. `license-scanner`'s `scan(component_id, repo_root)`.

  The component is ready exactly when the report's `overall` is
  `"pass"` and the scan's `blocked` is not `true`; it then adds no
  `not_ready_reasons` entry. Otherwise it adds exactly one, in place of
  `R-TRACK-017`'s:
  `<id>: environment differs (<changes>) — failed when run again here: <what>`,
  `<changes>` as `R-TRACK-017` builds it and `<what>` being
  `verification` when the report's `overall` is not `"pass"`, followed
  by ` (<R-ids>)`, the `R-id`s its `requirement_results` marks
  `"fail"`, sorted and joined by `, `, when there are any; else
  `license_scan`.

  Either way its `components` entry is a dict of the
  `ProvenanceCheckResult`'s fields plus `rerun`,
  `{"verification_report": <the report>, "license_scan": <the scan>}`.

  Nothing is recorded: this component writes no provenance, no attempt
  record and no other file for a re-run, so the next `check_readiness`
  finds the same miss. With `rerun_on_env_drift` false, or for any
  other `reason`, a hit or a sealed component, neither call is made, and
  a miss keeps `R-TRACK-017`'s entry, for `environment differs`
  `<id>: environment differs (<changes>) — hotdocs generate <id> re-verifies the committed code`.
  Both modules are loaded lazily, only when a component is first re-run
  (`D98`). `main` MUST accept `--rerun-on-env-drift`, which takes no
  value, as `interface/cli.md` says.
