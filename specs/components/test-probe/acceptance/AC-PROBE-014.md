# AC-PROBE-014

Covers: R-PROBE-011
Kind: generated-test

Each scenario uses `run-environment.md`'s stand-in tools.

```gherkin
Given a test file that imports qux and asserts qux.f() == 1, and the
  stand-in sandbox-exec
When probe is called on it
Then sandbox-exec.log has a line that runs pytest, and no finding has
  kind unsafe_signal

Given a test file whose lines are 1 "import os", 2 "import qux", 3
  "def test_x():", 4 "    assert qux.f() == 2 and False", 5
  "    os.kill(-1, 9)", and no tool found
When probe is called on it
Then ok is False, findings hold exactly one unsafe_signal finding with
  line 5 and a message ending "signals PID -1", and tests_run is 0
