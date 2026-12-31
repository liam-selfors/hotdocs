# Library

One module file, `component_gate_runner.py`, never a package;
`run_component_gates` and `main` are its top-level names.

```
run_component_gates(
    component_id: str, repo_root: Path, model: str | None, seed: int = 0,
    llm_backend=None, retry_feedback: list[str] | None = None, *,
    max_attempts: int = 3, mode: str = "single", allow_unisolated_exec: bool = False,
    reauthor: list[str] | None = None, allow_gaps: bool = False,
    reverify_only: bool = False,
) -> ComponentPipelineResult
```

`model`/`seed`/`llm_backend` are this component's own parameters
(`D86`). `model` is `None` only with `reverify_only` true
(`R-GATE-021`, `D471`). `retry_feedback`, `max_attempts`, `mode` and
`allow_unisolated_exec` go to `generation-loop`'s `run_attempts`
unchanged, and `repo_root` goes to every dependency exactly as
received, never resolved or converted. `run_component_gates` validates
nothing itself, reads no file but the committed manifest
(`R-GATE-011`, `R-GATE-019`), the frontmatter `depends_on` of each
`component.md` that `R-GATE-019` reaches, `testing.md`'s existence and the first
line of each committed test (`R-GATE-020`, `R-GATE-021`) and, for `R-GATE-015` and
`R-GATE-021`, the component's criteria and the
file names in its `generated-test/` directory, and changes files only as
`R-GATE-012`, `R-GATE-015` and `R-GATE-016` (test files) and `R-GATE-013` (keeping the
last verified files) say.

Each dependency `<slug>` is loaded from
`<repo_root>/gen/<slug>/<module>.py`, `<module>` being `<slug>` with
each `-` replaced by `_`, else from the tool root's copy (`D199`); each
`run_component_gates` call loads afresh, and only when a module's first
call is about to be made. Every call passes its arguments in the form
shown, positional or keyword. The first call, for every component, is
`provenance-checker`'s `current_sealed_key(component_id, repo_root)`: a
non-`None` result means the component is sealed and only the sealed
calls below are made (`D170`). On a non-sealed component, the calls
are, in this order:

1. `provenance-checker`'s `current_provenance_key(component_id,
   repo_root)`, then `check_provenance(component_id,
   key.spec_bundle_hash, key.gate_versions, repo_root,
   key.spec_bundle_parts)`, then `R-GATE-015`'s removals, then on a
   miss `R-GATE-016`'s (each path of `check_provenance`'s
   `code_changes`, absent read as `[]`, that starts with
   `verification/<slug>/generated-test/` and exists) — on a
   short-circuiting hit (`interface/data/ComponentPipelineResult.md`),
   nothing below is called, unless `reauthor` is a non-empty list: the
   run then goes on as a miss whose `reason` `R-GATE-011` lists
   (`R-GATE-012`), or step 1b applies; on a miss, `R-GATE-012`'s deletions come next,
   then `spec-reviewer`'s `open_contradictions(component_id, repo_root)`
   (`R-GATE-014`), which may end the run
1a. only on a miss whose `reason` is one `R-GATE-011` lists and none of
   whose `code_changes` starts with `gen/<slug>/` (`R-GATE-016`), or a hit `R-GATE-012` sends on: `make_closures` and `verify` as a sealed component's
   steps 1 and 2 below, then both scans as in 4. If they pass (`R-GATE-011`), read
   `<repo_root>/gen/<slug>/.provenance.json` as JSON (`<slug>` is
   `component_id` without `comp-`), call `write_provenance` as in 5
   with `verification_report`, `license_scan_result` and
   `secret_scan_result` these three results, `attempts` and
   `attempt_history` the manifest's, and `generation_result`
   `{"files": {}, "spec_bundle_hash": key.spec_bundle_hash}` plus the
   manifest's `model_pin` as `model`, its `prompt_version` and
   `retry_feedback`, and each field of its `generation` but
   `generator_version`; nothing below is called. Otherwise go on to 2
1b. only on a short-circuiting hit that `R-GATE-012` lets short-circuit
   (`R-GATE-019`, `R-GATE-020`, `D462`, `D465`): read
   `<repo_root>/gen/<slug>/.provenance.json` as JSON, a missing
   `indirect_code` or `testing_hash` key, or `null`, or a missing file,
   counting as absent,
   and whether `specs/components/<slug>/testing.md` exists. When
   `R-GATE-020` applies, `spec-bundle-assembler`'s
   `criterion_headers(component_id, repo_root)`, then the first line of
   each committed test it names. With stale tests, `R-GATE-020`'s path:
   `make_closures` and `verify` as in 1a, with no test file deleted
   first. Otherwise, when `R-GATE-019` applies,
   `verifier-orchestrator`'s `verify(component_id, repo_root,
   mutate=False)`, exactly those arguments. A refresh (either rule)
   calls `write_provenance` as in 1a, with `verification_report`,
   `license_scan_result` and `secret_scan_result` the manifest's
   `verification_report`, `license_scan` and `secret_scan`, unchanged
   (an absent one, or any absent field 1a copies, read as `null`), and
   no scan is run. A path that proceeds as a miss goes on to 2 and
   skips 1a
2. `spec-bundle-assembler`'s `assemble(component_id,
   repo_root=repo_root, mode="cold")`
3. `generation-loop`'s `run_attempts(component_id, bundle, repo_root,
   model, mode=mode, max_attempts=max_attempts,
   retry_feedback=retry_feedback, seed=seed, llm_backend=llm_backend,
   allow_unisolated_exec=allow_unisolated_exec, on_attempt=<callback>)`,
   which builds its own closures (`make_closures` is never called on
   this path); the callback passes its `generation_result` and
   `verification_report` arguments, unchanged, to `provenance-tracker`'s
   `write_attempt_record(component_id, generation_result,
   verification_report, key.spec_bundle_hash, repo_root)`
4. `license-scanner`'s `scan(component_id, repo_root)`, then
   `secret-scanner`'s `scan(repo_root)`
5. only if the loop's last `generation_result` has non-empty `files`
   and its last `verification_report` is not `None` (`R-GATE-006`):
   `provenance-writer`'s `write_provenance(component_id, inputs,
   repo_root)`, `inputs` the plain dict `{component_id,
   generation_result, verification_report, license_scan_result,
   secret_scan_result, provenance_hit: false, attempts,
   attempt_history, gate_versions: key.gate_versions, spec_bundle_parts:
   key.spec_bundle_parts, indirect_code: key.indirect_code,
   testing_hash: key.testing_hash}` (1a's and 1b's too): the loop's last
   results, the two scans', `attempts` the length of the loop's
   `attempts` list, and `attempt_history` that list (`R-GATE-008`)
6. only when the result is `blocked`: `R-GATE-013`'s move and restore,
   last of all

A sealed component (`R-GATE-007`) then makes exactly these calls, in
this order, and never `run_attempts`. With `reverify_only` true, it
first calls `provenance-checker`'s `check_sealed_provenance(component_id,
repo_root)`, and on a result whose `hit` is true makes none of them
(`R-GATE-017`, `D453`):

1. `generation-loop`'s `test_author, judge = make_closures(model, seed,
   repo_root, llm_backend)`
2. `verifier-orchestrator`'s `verify(component_id, repo_root,
   judge=judge, test_author=test_author)`
3. `license-scanner`'s `scan(component_id, repo_root)`, then
   `secret-scanner`'s `scan(repo_root)`
4. `provenance-writer`'s `write_sealed_provenance(component_id,
   inputs, repo_root)`, `inputs` the plain dict `{component_id, owners,
   source_path, source_hash, verifier_version, verification_report}`:
   the `SealedKey`'s four values and `verify`'s report

No dependency name beyond these lists is used: `ProvenanceInputs` is a
dict, never a class from `provenance-writer`. Results from every
dependency are read with dual dict-or-attribute access.

With `reverify_only` true (`R-GATE-017`, `D451`), steps 2, 3 and 5 of
the non-sealed list are never made: a miss is re-verified as in 1a when
its `reason` is `environment differs`, `dependency code differs`, `hash
formula differs`, `gates differ`, `tests differ` or `records differ`
(`R-GATE-011` adds `spec_bundle_hash differs`), else refused, and a run that does not end `reverified` or a hit is
`blocked`. `R-GATE-013`'s copy is then taken before `R-GATE-015`'s
removals, so a blocked run puts those back too.

With `reverify_only` true and `model` `None` (`R-GATE-021`, `D471`),
`make_closures` is never called: 1a calls `criterion_headers` as in 1b
in its place, a sealed component nothing, and `verify` gets
`(component_id, repo_root)` only.

CLI: see `specs/architecture/generate-cli.md`.

Implements: `specs/architecture/cli-conventions.md`, `specs/architecture/json-values.md`, `specs/architecture/generate-cli.md`
