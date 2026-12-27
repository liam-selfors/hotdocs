# AC-AGENT-016

Covers: R-AGENT-013
Kind: generated-test

Each scenario uses `run-environment.md`'s stand-in tools for "not
contained", `CONTAINER_ENGINES` set to `("/nonexistent/engine",)`, and
`allow_unisolated_exec=True`. Before the call, the test starts
`sleep 60` with `subprocess.Popen` in its own process group (no new
session), the "bystander".

```gherkin
Given a script that writes "work/widget.py" with lines that write
  os.getsid(0) and os.getpgrp() to <tmp>/ids.txt, calls check_import,
  then finish
When generate_agentic(bundle for comp-widget, "m", repo_root=<tmp>,
  allow_unisolated_exec=True) is called
Then check_import's recorded pair is ("0\n", false), neither number in
  ids.txt equals the calling process's os.getsid(0) or os.getpgrp(),
  and the bystander is running

Given a script that writes "work/widget.py" with the lines
  "import os, signal" and "os.kill(int('0'), signal.SIGKILL)", calls
  check_import, then finish
When generate_agentic is called the same way
Then it returns, check_import's recorded text does not begin "0\n",
  and the bystander is running

Given a script that writes "work/widget.py" with lines that write
  os.getpid() to <tmp>/child.pid and sleep 600 seconds, calls
  check_import, then finish
When generate_agentic runs the same way in a separate Python process,
  and SIGINT is sent to that process once child.pid exists
Then that process exits within 30 seconds with a nonzero code, 2
  seconds later the pid in child.pid is not running, and the bystander
  is running
```
