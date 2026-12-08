# AC-PROV-026

Covers: R-PROV-024
Kind: generated-test

```gherkin
Given run = asset_runner("schemas/manifest.schema.json") and the minimal
  valid call of specs/architecture/provenance-writer-fixtures.md:
  generation_result {"files": {}}, scan results {}, provenance_hit
  False, attempts 1, gate_versions {}, verification_report None
When write_provenance("comp-foo", inputs, tmp_path) runs
Then run("validate", [json.loads(<gen/foo/.provenance.json's text>)]) is []

Given inputs whose generation_result is {"spec_bundle_hash": "sha256:h",
  "model": "m", "prompt_version": "v1", "retry_feedback": ["R-FOO-001"],
  "files": {"foo.py": "x = 1\n"}, "mode": "agentic", "transcript_sha256":
  "sha256:t", "turns": 3, "tool_calls": 2, "isolation": "container"},
  verification_report {"overall": "pass", "assets": [S], "drivers": [D]}
  (testing.md), attempt_history [A], attempts 2, gate_versions
  {"generator": "g"}, spec_bundle_parts {"spec": "sha256:s",
  "dependency_code": "sha256:d"}, provenance_hit True, scan results {}
When write_provenance("comp-foo", inputs, tmp_path) runs
Then run("validate", [...]) is [] for both gen/foo/.provenance.json and
  verification/foo/.provenance.json, each parsed with json.loads
```
