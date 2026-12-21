# R-TRACK-019

**R-TRACK-019** — A capability whose `check_capability_provenance` misses
  with `reason` exactly `environment differs` MUST be handled as follows
  (`D443`). `<changes>` is built from the result's `environment_changes`
  as `R-TRACK-017` builds it for a component.

  With `rerun_on_env_drift` true, it is run again in the environment
  `check_readiness` runs in, by one call of
  `capability-scenario-verifier`'s `rerun_capability_scenarios(capability_id,
  repo_root)`, both positional; `run_capability_gates` is never called for it, even with a
  `model`, so no model is called and nothing is recorded. The capability
  is ready exactly when the returned report's entry for it has `overall`
  `"pass"`, and then adds no `not_ready_reasons` entry. Otherwise it adds
  exactly one: `R-TRACK-010`'s `has no capability scenarios` entry when
  its `scenarios` list is empty, else
  `<id>: environment differs (<changes>) — scenarios failed when run again here: <ids>`,
  `<ids>` the `id` of each scenario whose `result` is `"fail"`, in list
  order, joined by `, `. Either way its `capabilities` entry is a dict of
  the check result's fields plus `rerun`,
  `{"capability_scenario_report": <the report>}`.

  With `rerun_on_env_drift` false and `model` `None`, its one
  `not_ready_reasons` entry is
  `<id>: environment differs (<changes>) — pass --model for a fresh run, or --rerun-on-env-drift to run its committed tests here`.

  The dash is U+2014 with one space on each side. For any other `reason`
  `rerun_capability_scenarios` is never called: the capability's code,
  scenarios or gate changed, or its record cannot be trusted, and that
  needs a fresh run, `R-TRACK-010`'s
  `<id>: needs a fresh run; pass --model` when `model` is `None`.
