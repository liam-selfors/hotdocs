# AC-SCENARIO-025

Covers: R-SCENARIO-012
Kind: generated-test

P-X has one realizing component comp-foo, whose gen/foo/foo.py holds
"X = 1", and the one generated-test scenario CS-X-001. The test first
gets a current record as `testing.md`'s "A current record" says, then
overwrites the whole committed test
`verification/capabilities/P-X/generated-test/test_cs_x_001.py` with
the lines a scenario names; `rerun_capability_scenarios` runs it
whatever its header line says (`R-SCENARIO-009`). There is no box: `run-environment.md`'s
stand-in tools for "not contained". Every scenario makes the call in a separate Python process, the
"runner", that the test starts with `start_new_session=True`. The
runner first starts `sleep 60` with `subprocess.Popen` in its own
process group (no new session), the "bystander", writes its pid to
<tmp>/bystander.pid, then makes the call and writes the result as JSON
to <tmp>/result.json. A failing implementation can then end only the
runner's group, never the test's own process or what started it. "The
calling process" is the runner; the bystander is checked from the
test.

```gherkin
Given the committed test writes os.getsid(0) and os.getpgrp() to
  <tmp>/ids.txt and passes
When rerun_capability_scenarios("P-X", repo_root) is called
Then CS-X-001 is "pass", neither number in ids.txt equals the calling
  process's os.getsid(0) or os.getpgrp(), and the bystander is running

Given the committed test calls os.kill(int("0"), signal.SIGKILL), then
  os.killpg(os.getpgrp(), signal.SIGKILL)
When rerun_capability_scenarios("P-X", repo_root) is called
Then the runner writes result.json, CS-X-001 is "fail", and the bystander is running

Given the committed test starts a child with subprocess.Popen(...,
  start_new_session=True) writing its pid to <tmp>/child.pid and
  sleeping 600 seconds, then sleeps 600 seconds itself
When rerun_capability_scenarios("P-X", repo_root) runs and SIGINT is
  sent to the runner once child.pid exists
Then the runner exits within 30 seconds with a nonzero code, 2
  seconds later the pid in child.pid is not running, and the bystander
  is running
```
