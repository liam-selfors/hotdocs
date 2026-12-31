# Testing provenance-writer

## Schema instances

The criteria on `schemas/manifest.schema.json` (`R-PROV-024`) build
these Python literals. A = `{"number": 1, "outcome": "passed",
"retry_feedback": [], "error_category": None, "failed_requirements": [],
"transcript_sha256": None}`; S = `{"kind": "python", "path": ".",
"definition_sha256": None, "adapter_sha256": "sha256:a", "versions":
{"python": "3.14"}, "lockfile_sha256": None}`; D = `{"name": "browser",
"definition_sha256": None, "adapter_sha256": "sha256:b", "versions": {},
"lockfile_sha256": None}`; G = `{"mode": "single", "generator_version":
None, "transcript_sha256": None, "turns": None, "tool_calls": None,
"isolation": None}`. M, a valid manifest, is, in this key order:

```python
{"spec_bundle_hash": None, "spec_bundle_parts": None, "model_pin": None,
 "prompt_version": None, "retry_feedback": None, "generation": G,
 "attempts": 1, "attempt_history": [A], "pipeline_version": "v1",
 "gate_versions": {"generator": "g"}, "provenance_hit": False,
 "generated_at": "2026-01-01T00:00:00Z",
 "verification_run_id": "foo-attempt-1", "verification_report": None,
 "license_scan": {}, "secret_scan": {}, "assets": [S], "drivers": [D],
 "code_files": {"gen/foo/foo.py": "sha256:c"}, "depends_on": [],
 "indirect_code": None, "testing_hash": None}
```

"M with k: v" is M with key `k`'s value replaced by `v` (or `k` added
last); "X with every value None" is X with each of its values `None`.

## Hash values

A test builds every hash-shaped value in code from one repeated
character, such as `"sha256:" + "a" * 64`, never from a literal of
mixed hex or base64 digits: the
repository's secret scan reads such literals as secrets.
