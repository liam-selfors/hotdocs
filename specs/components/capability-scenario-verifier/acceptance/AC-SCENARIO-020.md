# AC-SCENARIO-020

Covers: R-SCENARIO-004
Kind: generated-test

One capability P-X with one realizing component and one generated-test
scenario whose fake author_test returns a passing test. The planted
python adapter's provision returns the "versions" that a file beside it,
versions.json, holds, so a test can change them between calls.

```gherkin
Given versions {"python": "3.14.6", "packages": {"a": "1.0", "b": "2.0"}},
  no lock, and run_capability_gates("P-X", repo_root, "m") called once
When versions become {"python": "3.14.7", "packages": {"b": "2.1", "c":
  "0.1"}} and check_capability_provenance("P-X", repo_root) is called
Then hit is false, the report is null, reason is "environment differs"
  and environment_changes is exactly ["python: a removed (1.0)",
  "python: b 2.0 -> 2.1", "python: c added (0.1)",
  "python: python 3.14.6 -> 3.14.7"]

When versions become {"python": "3.14.6", "packages": "sha256:ab"} and
  the check is called
Then reason is "environment differs" and environment_changes is exactly
  ["python: packages changed"]

Given the original versions again
When environments/python/requirements.lock is written with "x==1\n"
Then the check's reason is "environment differs" and environment_changes
  is ["python: lockfile changed"]

Given the changed versions, and a byte of the realizing component's code
  changed too
When the check is called
Then reason is "content differs" and environment_changes is []

Given every change above undone (the original versions, no lock, the
  original code), and only the record's model replaced by
  "--repo-root=/x", then by "", then by "claude-cli:m"
When the check is called for each
Then reason is "model is not a model id" with hit false for the first
  two, and hit is true with reason null for the third

Given no record
When the check is called
Then reason is "no record"
```
