# AC-PROV-027

Covers: R-PROV-024
Kind: generated-test

M is testing.md's valid manifest; P is the pattern
^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$.

```gherkin
Given run = asset_runner("schemas/manifest.schema.json")
When run("validate", [instance]) is called for each instance below
Then it returns exactly the list given:
  M -> []
  None -> ["/: expected object"]
  {} -> ["/: missing <k>" for each of M's 18 keys, in M's order]
  M with every value None -> ["/generation: expected object",
    "/attempts: expected integer", "/attempt_history: expected array",
    "/pipeline_version: expected string", "/gate_versions: expected
    object", "/provenance_hit: expected boolean", "/generated_at: expected
    string", "/verification_run_id: expected string", "/license_scan:
    expected object", "/secret_scan: expected object", "/assets: expected
    array", "/drivers: expected array"]
  M with extra: 1 -> ["/: unexpected extra"]
  M with retry_feedback: [None] -> ["/retry_feedback/0: expected string"]
  M with gate_versions: {"generator": None} -> ["/gate_versions/generator:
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
