# AC-GATE-006

Covers: R-GATE-006
Kind: generated-test

```gherkin
Given current_sealed_key returning None, current_provenance_key
  returning a key with gate_versions {"verifier": "v@1"},
  check_provenance returning hit false, a faked run_attempts that calls
  on_attempt once per attempt entry and returns passed true with two
  attempt entries and a generation result with one file, and a faked
  write_attempt_record that writes one file into
  .hotdocs/attempts/comp-foo/ per call
When run_component_gates is called
Then write_provenance was called once, after both scans, with inputs
  whose gate_versions is {"verifier": "v@1"}, provenance_hit is false,
  attempts is 2 (with .hotdocs/attempts/comp-foo/ holding three files
  from an earlier run before the call), attempt_history is the two attempt entries, and
  generation_result, verification_report, license_scan_result and
  secret_scan_result are the faked dependencies' results

Given instead the loop returns passed false, its last attempt's outcome
  is "generation_failed", and its last generation result has files {} and model_call_error {"category": "network",
  "message": "down"}
When run_component_gates is called
Then write_provenance was never called

Given instead the loop returns passed false, its last attempt's outcome
  is "surface_failed", its last generation result has one file, its
  verification_report is None, and its surface_report is {"ok": false,
  "findings": [{"kind": "asset_error", "message": "static/a.js: no
  interface file"}]}
When run_component_gates is called
Then write_provenance was never called, block_reason is
  "surface_check_failed", verification is None, and the result's
  surface_report is the loop's
```
