# AC-VERIFY-042

Covers: R-VERIFY-023
Kind: generated-test

Each scenario uses comp-qux with one current cached test, and no box:
`run-environment.md`'s stand-in tools for "not contained". Every scenario makes the call in a separate Python process, the
"runner", that the test starts with `start_new_session=True`. The
runner first starts `sleep 60` with `subprocess.Popen` in its own
process group (no new session), the "bystander", writes its pid to
<tmp>/bystander.pid, then makes the call and writes the result as JSON
to <tmp>/result.json. A failing implementation can then end only the
runner's group, never the test's own process or what started it. "The
calling process" is the runner; the bystander is checked from the
test.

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
Then the runner writes result.json, that criterion is fail, and the bystander is
  running

Given DEFAULT_TEST_TIMEOUT set to 300 and the cached test starts a
  child with subprocess.Popen(..., start_new_session=True) writing its
  pid to <tmp>/child.pid and sleeping 600 seconds, then sleeps 600
  seconds itself
When verify runs and SIGINT is sent to the runner once child.pid
  exists
Then the runner exits within 30 seconds with a nonzero code, 2
  seconds later the pid in child.pid is not running, and the bystander
  is running
```
