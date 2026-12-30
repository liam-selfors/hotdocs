# AC-AGENT-015

Covers: R-AGENT-012
Kind: generated-test

Each scenario uses `run-environment.md`'s stand-in tools, and
`CONTAINER_ENGINES` set to `("/nonexistent/engine",)`.

```gherkin
Given the stand-in sandbox-exec, and a script that writes
  "work/widget.py" with "A = 1", calls check_import, then finish
When generate_agentic(bundle for comp-widget, "m", repo_root=<tmp>,
  allow_unisolated_exec=True) is called
Then check_import's recorded pair is ("0\n", false), and
  sandbox-exec.log has exactly one line that is not the probe, and that
  line holds "import widget"

Given no tool found, and a script that writes "work/widget.py" with
  "import os" and "def stop():" and "    os.kill(-1, 9)", calls
  check_import, then finish
When generate_agentic is called the same way
Then check_import's recorded pair is an error whose text begins "not
  run while test runs are not contained: " and holds "signals PID -1"
```
