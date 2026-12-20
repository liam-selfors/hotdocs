# AC-GATE-012

Covers: R-GATE-012
Kind: generated-test

```gherkin
Given the faked dependencies with check_provenance returning
  {"hit": false, "reason": "spec changed"}, a run_attempts stand-in that
  records whether verification/foo/generated-test/test_ac_foo_001.py
  exists when it is called, a
  specs/components/foo/acceptance/AC-FOO-001.md holding the line
  "Kind: generated-test", and that test file existing
When main(["generate", "comp-foo", "--model=m", "--reauthor=AC-FOO-001",
  "--repo-root=<repo_root>"]) runs
Then the run_attempts stand-in recorded that the file did not exist

Given the same files, `testing.md`'s committed manifest,
  check_provenance returning a hit, {"hit": true, "reason": null} with
  a passing verification_report and a license_scan {"blocked": false},
  a verify stand-in that records whether the test file exists when it
  is called and returns overall "pass", and scans returning
  {"blocked": false} and {"flagged": false}
When main runs the same arguments
Then it returns 0, the verify stand-in recorded that the file did not
  exist, run_attempts was never called and write_provenance was called
  once

Given the same files and stand-ins
When main(["generate", "comp-foo", "--model=m",
  "--repo-root=<repo_root>"]) runs, with no --reauthor
Then it returns 0, the test file still exists, and verify and
  write_provenance were never called

Given --reauthor=AC-FOO-009, which has no acceptance file
When main runs generate for comp-foo with --model=m
Then it returns 2, its first stderr line starts "usage error: " and
  contains "AC-FOO-009 is not a generated-test criterion of comp-foo",
  and no stand-in recorded any call
```
