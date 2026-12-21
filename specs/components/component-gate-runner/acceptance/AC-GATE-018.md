# AC-GATE-018

Covers: R-GATE-009
Kind: generated-test

The layout scripts read (`D440`), with the faked dependencies of
AC-GATE-009.

```gherkin
Given a provenance miss, a faked run_attempts returning passed true with
  one attempt entry {"number": 1, "outcome": "passed"}, a license scan
  with blocked false and a secret scan with flagged false
When main(["generate", "comp-foo", "--model=m",
  "--repo-root=<repo_root>"]) runs
Then it returns 0 and the first four lines of its stdout are exactly
  "comp-foo: passed", "attempt 1: passed",
  "license_scan blocked: false" and "secret_scan flagged: false"

Given a short-circuiting provenance hit whose license_scan has blocked
  false and whose secret_scan has flagged true
When main runs the same way
Then it returns 0 and the first three lines of its stdout are exactly
  "comp-foo: provenance hit", "license_scan blocked: false" and
  "secret_scan flagged: true"

Given a provenance miss with reason "no manifest" and a stand-in
  spec-reviewer at <repo_root>/gen/spec-reviewer/spec_reviewer.py whose
  open_contradictions returns [{"criterion_id": "AC-FOO-001",
  "missing": "two vs three"}]
When main runs the same way
Then it returns 1 and the first three lines of its stdout are exactly
  "comp-foo: spec_contradiction", "license_scan blocked: null" and
  "secret_scan flagged: null"

Given the provenance miss and run_attempts of the first scenario
When main runs with --format=json added
Then its stdout is exactly one line, which parses as JSON
```
