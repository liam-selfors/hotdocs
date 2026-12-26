# AC-RUNENV-011

Covers: R-RUNENV-011
Kind: generated-test

Each scenario writes the named source to a file under pytest's
`tmp_path`; nothing in it is ever run.

```gherkin
Given a.py holding, on lines 1 to 6, "import os", "from os import kill as
  k", "import signal", "os.kill(-1, 9)", "k(0, signal.SIGKILL)",
  "os.killpg(-pgid, 9)", and b.py holding "import os" then
  "os.kill(pid, 9)" then "os.kill(os.getpid(), 9)"
When unsafe_signals([a.py, b.py]) is called
Then it returns exactly ["<a.py>:4: signals PID -1", "<a.py>:5: signals
  PID 0", "<a.py>:6: signals PID -pgid"], <a.py> being the path as given

Given a file that does not parse, and a file named notes.txt holding
  "os.kill(-1, 9)"
When unsafe_signals is called with both
Then it returns []

Given m.py defining, from line 1, "import os", "import subprocess",
  "def stop(p):" with body "os.kill(p, 9)" on line 4, "def tidy(ps):"
  with body lines 6 "for p in ps:" and 7 "    stop(p)", "def pk():"
  with body "subprocess.run(['pkill', 'x'])" on line 9, "def quit(pr):"
  with body "pr.terminate()" on line 11, and "def plain(x):" with body
  "return x + 1" on line 13
When signalling_lines(m.py) is called
Then it returns exactly the set {3, 4, 5, 6, 7, 8, 9, 10, 11}: stop
  sends one, tidy calls stop, pk runs pkill, quit calls terminate, and
  plain sends none
```
