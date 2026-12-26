# AC-SCENARIO-024

Covers: R-SCENARIO-011
Kind: generated-test

P-X has one realizing component comp-foo, whose gen/foo/foo.py holds
"X = 1", and the one generated-test scenario CS-X-001. With the
stand-in sandbox-exec in place, the test first gets a current record as
`testing.md`'s "A current record" says, then overwrites the committed
test `verification/capabilities/P-X/generated-test/test_cs_x_001.py`
with the lines a scenario names; `rerun_capability_scenarios` runs it
whatever its header line says (`R-SCENARIO-009`). Each scenario then
sets up `run-environment.md`'s stand-in tools as it names.

```gherkin
Given the committed test's one function asserts
  os.environ["HOTDOCS_CONTAINED"] == "1", and the stand-in sandbox-exec
When rerun_capability_scenarios("P-X", repo_root) is called
Then CS-X-001 is "pass", and sandbox-exec.log has a line, not the
  probe, written while rerun_capability_scenarios ran

Given the committed test's lines are "import os", "def test_x():",
  "    assert False", "    os.kill(-1, 9)", and no tool found
When rerun_capability_scenarios("P-X", repo_root) is called
Then CS-X-001 is "fail" with "environment": true and a reason that
  begins "not run while test runs are not contained: <absolute path of
  test_cs_x_001.py>:4: signals PID -1; "
```
