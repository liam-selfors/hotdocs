# AC-PROV-027

Covers: R-PROV-024
Kind: generated-test

M is testing.md's valid manifest. REQUIRED is this list, written out in
the test, never taken from M or counted, so a field added to the schema
fails with its name: spec_bundle_hash, spec_bundle_parts, model_pin,
prompt_version, retry_feedback, generation, attempts, attempt_history,
pipeline_version, gate_versions, provenance_hit, generated_at,
verification_run_id, verification_report, license_scan, secret_scan,
assets, drivers, code_files, depends_on, indirect_code, testing_hash. P is the pattern
^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$.

```gherkin
Given run = asset_runner("schemas/manifest.schema.json")
When run("validate", [instance]) is called for each instance below
Then it returns exactly the list given:
  M -> []
  None -> ["/: expected object"]
  {} -> ["/: missing <k>" for each name k in REQUIRED, in its order]
  M with every value None -> ["/generation: expected object",
    "/attempts: expected integer", "/attempt_history: expected array",
    "/pipeline_version: expected string", "/gate_versions: expected
    object", "/provenance_hit: expected boolean", "/generated_at: expected
    string", "/verification_run_id: expected string", "/license_scan:
    expected object", "/secret_scan: expected object", "/assets: expected
    array", "/drivers: expected array",
    "/code_files: expected object", "/depends_on: expected array"]
  M with extra: 1 -> ["/: unexpected extra"]
  M with retry_feedback: [None] -> ["/retry_feedback/0: expected string"]
  M with gate_versions: {"generator": None} -> ["/gate_versions/generator:
    expected string"]
  M with code_files: {"a.py": None} -> ["/code_files/a.py: expected
    string"]
  M with depends_on: [None] -> ["/depends_on/0: expected string"]
  M with indirect_code: {"ledger": None} -> ["/indirect_code/ledger:
    expected string"]
  M with generated_at: "2026-01-01" -> ["/generated_at: does not match " + P]
  M with verification_run_id: "foo-1" -> ["/verification_run_id: does not
    match -attempt-[0-9]+$"]
  M with spec_bundle_parts: {} -> ["/spec_bundle_parts: missing spec",
    "/spec_bundle_parts: missing dependency_code"]
  M with spec_bundle_parts: {"spec": None, "dependency_code": None} ->
    ["/spec_bundle_parts/spec: expected string",
    "/spec_bundle_parts/dependency_code: expected string"]
  M with spec_bundle_parts: {"spec": "s", "dependency_code": "d", "x": 1}
    -> ["/spec_bundle_parts: unexpected x"]
```
