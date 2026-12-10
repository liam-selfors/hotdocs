# AC-GATE-016

Covers: R-GATE-009
Kind: generated-test

The failing comparison shown to the person (`D433`), with the faked
dependencies of AC-GATE-009.

```gherkin
Given a provenance miss and a faked run_attempts whose last attempt is
  "verification_failed" and whose report has one criterion AC-FOO-002
  with result "fail", failure_origin "implementation" and
  failure_detail message "kind differs", expected "value_conflict" and
  actual "x" repeated 400 times
When main(["generate", "comp-foo", "--model=m",
  "--repo-root=<repo_root>"]) runs
Then it returns 1 and prints text containing "AC-FOO-002: kind differs",
  the line "  expected: 'value_conflict'" and a line "  actual: "
  followed by exactly the first 300 characters of repr("x" * 400)

Given the same, but failure_detail holds only the message
When main runs the same way
Then its text has no line starting with "  expected:" or "  actual:"
```
