# R-SCENARIO-006

**R-SCENARIO-006** — The provenance key is `content_hash` and
  `environment` (`D443`). `content_hash` is `"sha256:"` plus the SHA-256 over, in order, the bytes of the
  capability's own `specs/product/<name>.md`; then, for each component
  in the realizing set (`R-SCENARIO-002`) in component-id order, its id
  and every regular file under its code directory in sorted relative-path
  order — excluding any `__pycache__` directory and any file named
  `.provenance.json` — as relative path and bytes, every field
  `\0`-terminated. A component with no code directory contributes its id
  alone.

  `environment` is an object with exactly `lockfile_sha256`, `"sha256:"`
  plus the SHA-256 of the bytes of
  `environments/python/requirements.lock`, or `null` when there is none,
  and `versions`, mapping `"python"` to the `python` asset entry's
  `versions` and each declared driver's name to its entry's `versions`,
  from `prepare_capability(capability_id, repo_root)` (called once per
  key; `{}` for an entry it could not provision). An environment change
  so makes the record a miss (`D345`, `D373`) that says what changed.

  `content_hash` covers actual code, not `spec_bundle_hash`, which would reopen the
  blind spot this component closes (`D2`).

  The record is `verification/capabilities/<capability_id>/.provenance.json`,
  a JSON object (sorted keys, two-space indent) with exactly
  `capability_id`, `gate_version`, `content_hash`, `environment`,
  `realizing_components`
  (sorted ids), `capability_scenario_report` (this capability's report),
  `model` (string or `null`), and `seed`. Only `run_capability_gates`
  writes it, after a fresh run. `gate_version` is the module constant
  `GATE_VERSION`, `"capability_scenario_verifier@5.0.0"` (`D443`); any
  change to what a recorded report means (how a scenario is authored,
  run or judged, `R-SCENARIO-001`, `005`, `007`, `008`) or to this hash
  MUST raise it here.
