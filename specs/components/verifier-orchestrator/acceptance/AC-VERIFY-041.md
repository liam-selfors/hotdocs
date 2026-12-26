# AC-VERIFY-041

Covers: R-VERIFY-022
Kind: generated-test

Each scenario uses `run-environment.md`'s stand-in tools.

```gherkin
Given comp-qux whose qux() returns 2 * 2, one generated-test criterion
  whose current cached test asserts qux.qux() == 4 and
  os.environ["HOTDOCS_CONTAINED"] == "1", and the stand-in sandbox-exec
When verify runs
Then the criterion is pass, the report's containment is "contained by
  sandbox-exec", and sandbox-exec.log has a line whose arguments begin
  "-p (version 1)(allow default)(deny signal)(allow signal (target
  same-sandbox))" and that names the test's file

Given the same comp-qux with gen/qux/qux.py also defining stop(), whose
  body is os.kill(-1, 9) and which nothing calls, and no tool found
When verify runs
Then the criterion is fail with failure_origin "environment" and a
  message that begins "not run while test runs are not contained:
  <absolute path of qux.py>:<line>: signals PID -1; " and says the test
  needs a box, and containment starts with "not contained:"
```
