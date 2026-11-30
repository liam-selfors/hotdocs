# AC-VERIFY-036

Covers: R-VERIFY-003
Kind: generated-test

The fixture component `comp-foo`: `gen/foo/foo.py` holds exactly
`def run():\n    return 1\n`, its interface documents `run()`, and its
criteria are AC-FOO-001, an `llm-judge` criterion, and AC-FOO-002, a
`generated-test` criterion whose committed test, when it runs, writes
the file `<repo_root>/ran.txt` and passes.

```gherkin
Given that fixture and a judge callable that records whether
  <repo_root>/ran.txt exists when it is called, and returns
  {"result": "pass", "rationale": "ok"}
When verify("comp-foo", repo_root, judge=<it>) runs
Then the judge was called once and ran.txt existed at that moment, and
  the report's criteria are listed as AC-FOO-001 then AC-FOO-002
```
