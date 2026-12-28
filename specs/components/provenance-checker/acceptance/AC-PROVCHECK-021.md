# AC-PROVCHECK-021

Covers: R-PROVCHECK-015
Kind: generated-test

The fake `python` adapter and its expected entry P: `testing.md`. The
repo_root holds gen/foo/foo.py ("x = 1\n") and
verification/foo/generated-test/test_ac_foo_001.py ("def test(): assert
f()\n"). The manifest has spec_bundle_hash H, gate_versions {},
verification_report {"criteria": []}, license_scan and secret_scan {},
assets [P], drivers [] and code_files provenance-writer's
code_files("comp-foo", repo_root), written to both gen/foo/ and
verification/foo/ before any change below.

Only "Given also" goes on from the scenario before it; every other
scenario starts again from the files and manifests above.

```gherkin
When check_provenance("comp-foo", "H", {}, repo_root) is called
Then hit is true and code_changes == []

Given the test's body replaced with "def test(): assert True\n"
When check_provenance is called
Then hit is false, reason is "tests differ" and code_changes is
  ["verification/foo/generated-test/test_ac_foo_001.py"]

Given also "y = 2\n" appended to gen/foo/foo.py
When check_provenance is called
Then reason is "code differs" and code_changes is ["gen/foo/foo.py",
  "verification/foo/generated-test/test_ac_foo_001.py"]

Given instead verification/foo/.provenance.json replaced with the same
  manifest but verification_run_id "bar-attempt-1"
When check_provenance is called
Then reason is "records differ" and code_changes == []

Given instead the manifest, with no code_files key, written to both copies
When check_provenance is called
Then reason is "hash formula differs" and code_changes == []

Given the test's body replaced as above and check_provenance called
  with spec_bundle_hash "OTHER"
Then reason is "spec_bundle_hash differs" and code_changes is
  ["verification/foo/generated-test/test_ac_foo_001.py"]
```
