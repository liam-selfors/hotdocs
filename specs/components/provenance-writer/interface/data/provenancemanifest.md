# provenance manifest

The manifest's definition: its top-level keys are exactly these
(`D377`).

```json
{
  "spec_bundle_hash": "sha256:...",
  "spec_bundle_parts": {"spec": "sha256:...", "dependency_code": "sha256:..."},
  "model_pin": "claude-sonnet-5",
  "prompt_version": "v1",
  "retry_feedback": null,
  "generation": {"mode": "single", "generator_version": "generator@3.0.0+v11",
                 "transcript_sha256": null, "turns": 1, "tool_calls": 0, "isolation": null},
  "attempts": 2,
  "attempt_history": [{"number": 1, "outcome": "verification_failed", "retry_feedback": [],
                       "error_category": null, "failed_requirements": ["R-FOO-002"],
                       "transcript_sha256": null}],
  "pipeline_version": "v1",
  "gate_versions": { "compiler": "1.0.0", "license_scanner": "k-gram@1.0.0" },
  "provenance_hit": false,
  "generated_at": "2026-01-01T00:00:00Z",
  "verification_run_id": "comp-x-attempt-1",
  "verification_report": { "...": "a VerificationReport" },
  "license_scan": { "...": "a LicenseScanResult" },
  "secret_scan": { "...": "a SecretScanResult" },
  "assets": [{"kind": "javascript", "path": "static/app.js", "definition_sha256": "sha256:...",
              "adapter_sha256": "sha256:...", "versions": {"node": "24.1.0"},
              "lockfile_sha256": null}],
  "drivers": [],
  "code_files": {"gen/x/x.py": "sha256:...",
                 "verification/x/generated-test/test_ac_x_001.py": "sha256:..."},
  "depends_on": ["comp-bar", "comp-baz"],
  "indirect_code": {"ledger-modeler": "sha256:..."},
  "testing_hash": "sha256:..."
}
```

`assets` and `drivers` are the `verification_report`'s, verbatim
(`R-PROV-022`). `code_files` is `code_files(component_id, repo_root)`
as the manifest is written (`R-PROV-025`, `D449`). `depends_on` is a
sorted list of strings (`R-PROV-026`, `D454`). `indirect_code` (an object
whose values are strings) and `testing_hash` (a string) are the inputs'
(`R-PROV-027`), each `null` when absent there.

**Shape.** Every key shown is always present, in every object, and no
other key appears in the manifest, `spec_bundle_parts`, `generation`, an
`attempt_history` entry, an `assets` entry or a `drivers` entry. A copied
value absent from its source is `null`, so these may be `null`, and are
otherwise of the type given: `spec_bundle_hash`, `model_pin`,
`prompt_version` (strings), `spec_bundle_parts` (an object of two
strings), `indirect_code` (an object of strings), `testing_hash` (a
string), `retry_feedback` (a list of strings), `verification_report`
(an object); in `generation`, `generator_version`, `transcript_sha256`,
`isolation` (strings) and `turns`, `tool_calls` (integers). Nothing else
is ever `null`: `generation.mode`, `pipeline_version`, `generated_at`
(`YYYY-MM-DDTHH:MM:SSZ`) and `verification_run_id`
(`<slug>-attempt-<attempts>`) are strings; `attempts` an integer;
`provenance_hit` a boolean; `gate_versions` and `code_files` objects
whose values are strings; `license_scan` and `secret_scan` objects, their content their
producers'. An `attempt_history` entry has `number` (integer), `outcome`
(string), `retry_feedback` and `failed_requirements` (lists of strings),
`error_category` and `transcript_sha256` (string or `null`). An `assets`
entry has `kind`, `path`, `adapter_sha256` (strings), `definition_sha256`
and `lockfile_sha256` (string or `null`) and `versions` (an object whose
values are strings); a `drivers` entry has `name` (string) and an
`assets` entry's `definition_sha256`, `adapter_sha256`, `versions` and
`lockfile_sha256`. No string here is a closed set: `mode`, `outcome`,
`error_category` and `isolation` take whatever their producers give.
`schemas/manifest.schema.json` states this shape
(`interface/assets/manifest.schema.json.md`).
