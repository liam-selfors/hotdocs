# AC-VERIFY-042

Covers: R-VERIFY-023
Kind: generated-test

Each scenario uses comp-qux with one current cached test, and no box:
`run-environment.md`'s stand-in tools for "not contained". Before
`verify` is called, the test starts `sleep 60` with `subprocess.Popen`
in its own process group (no new session), the "bystander".

```gherkin
Given the cached test writes os.getsid(0) and os.getpgrp() to
  <tmp>/ids.txt and passes
When verify runs
Then that criterion is pass, neither number in ids.txt equals the
  calling process's os.getsid(0) or os.getpgrp(), and the bystander is
  running

Given the cached test calls os.kill(int("0"), signal.SIGKILL), then
  os.killpg(os.getpgrp(), signal.SIGKILL)
When verify runs
Then verify returns, that criterion is fail, and the bystander is
  running

Given DEFAULT_TEST_TIMEOUT set to 300 and the cached test starts a
  child with subprocess.Popen(..., start_new_session=True) writing its
  pid to <tmp>/child.pid and sleeping 600 seconds, then sleeps 600
  seconds itself
When verify runs in a separate Python process, and SIGINT is sent to
  that process once child.pid exists
Then that process exits within 30 seconds with a nonzero code, 2
  seconds later the pid in child.pid is not running, and the bystander
  is running
```
