# AC-VERIFY-037

Covers: R-VERIFY-019
Kind: generated-test

The fixture component `comp-foo`: `gen/foo/foo.py` holds exactly
`def run():\n    return 1\n`, its interface documents `run()`, and its one
criterion AC-FOO-001 is a `generated-test` criterion whose committed test
file defines `class DriverMisuse(AttributeError): pass` and a test that
raises `DriverMisuse("browser driver: Element has no drag; see specs/architecture/test-driver-browser.md")`.

```gherkin
Given that fixture and no test author
When verify("comp-foo", repo_root) runs
Then AC-FOO-001's result is "fail" with failure_origin "test", the
  committed test file no longer exists, and the overall verdict is "fail"

Given the same fixture, but the test raises
  AttributeError("'Element' object has no attribute 'drag'") instead
When verify runs
Then AC-FOO-001's failure_origin is "implementation" and its committed
  test file still exists
```
