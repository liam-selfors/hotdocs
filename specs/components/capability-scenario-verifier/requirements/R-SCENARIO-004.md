# R-SCENARIO-004

**R-SCENARIO-004** — MUST expose `check_capability_provenance(capability_id,
  repo_root)` and `run_capability_gates(capability_id, repo_root,
  model=None, seed=0, llm_backend=None, *, rerun=False)`, each returning a
  `CapabilityProvenanceCheckResult` (`D89`, `D92`, `D174`). An unknown
  `capability_id` — no `specs/product/*.md` whose frontmatter `id` is it
  — raises `UnknownCapabilityError` from both.

  `check_capability_provenance` is a pure read, `provision` aside. It
  compares the committed record with the current key (`R-SCENARIO-006`).
  `hit` is `true`, with `reason` `null` and the record's
  `capability_scenario_report`, iff none of these applies; else `hit` is
  `false`, the report is `null`, and `reason` is the first that does
  (`D443`):

  1. `no record`: no file, or one that is not a JSON object;
  2. `gate version differs`: its `gate_version` is not the current one;
  3. `content differs`: its `content_hash` is not the current one;
  4. `model is not a model id`: its `model` is a string that is blank or
     starts with `-` (`D444`);
  5. `environment failure recorded`: its report has a scenario entry with
     `"environment": true` (`R-SCENARIO-001`, `D403`);
  6. `environment differs`: its `environment` is not the current one.

  A recorded **failing** report is still a hit: fixing the cause changes
  the content, and so the key. An environment failure is not, since
  fixing the environment may change no key.

  `run_capability_gates` checks first. On a hit, with `rerun` false, it
  returns that result unchanged: no dependency but `run-environment`
  loaded, no scenario run, nothing written, and no `model` needed. On a
  miss with `model` `None` it raises `ModelRequiredError` before
  running or writing anything. Otherwise it runs the capability's
  scenarios (`R-SCENARIO-001`) with the callables `R-SCENARIO-007` and
  `R-SCENARIO-008` build, writes the fresh record, and returns `hit`
  `false`, the check's `reason` and `environment_changes`, and the fresh
  report for just this capability. A failing run is recorded exactly
  like a passing one.
