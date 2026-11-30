# AC-VERIFY-035

Covers: R-VERIFY-005
Kind: generated-test

The fixture component `comp-foo`: `gen/foo/foo.py` holds exactly
`def run():\n    return 1\n`, its interface documents `run()`, and its
criteria are AC-FOO-001, a `generated-test` criterion whose committed
test passes, and AC-FOO-002, an `llm-judge` criterion whose file has the
line `Screenshots: AC-FOO-001` after its `Kind:` line.

```gherkin
Given that fixture and a judge callable that records the criterion ids
  of the bundles it receives and returns {"result": "fail", "rationale":
  "too dark"}
When verify("comp-foo", repo_root, judge=<it>) runs
Then the judge was called once, for AC-FOO-002; AC-FOO-002's result is
  "fail" with rationale "too dark"; and the overall verdict is "pass"

Given the same, but AC-FOO-002's file has no Screenshots: line
When verify runs
Then the overall verdict is "fail"
```
