# AC-PROV-030

Covers: R-PROV-025
Kind: generated-test

The repo_root holds gen/foo/foo.py ("x = 1\n"), gen/foo/static/a.js
("a\n"), gen/foo/__pycache__/foo.cpython-314.pyc (b"\x00"),
gen/foo/.overrides.json ("[]"), gen/foo/.provenance.json ("{}"),
verification/foo/generated-test/test_ac_foo_001.py ("def test(): pass\n"),
verification/foo/conftest.py ("") and verification/foo/.provenance.json
("{}"). h(b) is "sha256:" plus the lowercase hex SHA-256 of b.

```gherkin
When code_files("comp-foo", repo_root) is called
Then it returns exactly {"gen/foo/foo.py": h(b"x = 1\n"),
  "gen/foo/static/a.js": h(b"a\n"),
  "verification/foo/generated-test/test_ac_foo_001.py":
  h(b"def test(): pass\n")}, its keys in that order

When code_files("comp-bar", repo_root) is called
Then it returns {}

Given a complete set of ProvenanceInputs for comp-foo
When write_provenance runs
Then both written manifests' code_files equal that first dict, and the
  files code_files reads are unchanged
```
