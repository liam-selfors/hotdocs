# R-SCENARIO-009

**R-SCENARIO-009** — MUST expose `rerun_capability_scenarios(capability_id,
  repo_root)` (`D443`), returning a `CapabilityScenarioReport` with just
  this capability. It runs the capability's committed tests again in the
  environment it is called in, calls no model and records nothing. Its
  caller has just had `environment differs` from
  `check_capability_provenance`, so the record's code and scenarios are
  the current ones. An unknown `capability_id` raises
  `UnknownCapabilityError`.

  Each scenario of the capability, by its `kind`:

  - `generated-test`: its committed test, at the path `R-SCENARIO-007`
    gives, is run as `R-SCENARIO-005` runs a test, whatever its header
    line says: it is the test the record's verdict came from. With no
    such file the entry is `fail` with reason `no committed test`.
  - `compiled`: it is compiled as `R-SCENARIO-001` says, and its source
    is written to and run from a temporary directory outside
    `repo_root`, removed afterwards.
  - `llm-judge`: it is not judged again. Its entry is the committed
    record's entry with that `id`, plus `"recorded": true`: the verdict
    is about the scenario and the code, and neither has changed. When the
    record cannot be read or has no such entry, the entry is `fail` with
    reason `no recorded verdict`.

  `overall`, `reason` and `"environment"` are as `R-SCENARIO-001` says.
  The environment is prepared once, as `R-SCENARIO-005` says.

  `test-author` and `llm-endpoint` are never loaded, and no file under
  `repo_root` is created, changed or deleted: not the record, and not a
  test.
