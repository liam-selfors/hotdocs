# AC-UPLINK-008

Covers: R-UPLINK-005
Kind: generated-test

The shim works where the upstream is installed, and says why where it
is not.

```gherkin
Given the upstream environment (`testing.md`) and a file
  tmp_path / "shim.py" holding shim_source("up", "upfoo", "foo")
When py runs, with subprocess, the program
  "import importlib.util as u,sys\ns=u.spec_from_file_location('up__foo',sys.argv[1])\nm=u.module_from_spec(s)\ns.loader.exec_module(m)\nprint(m.double(21))"
  with str(tmp_path / "shim.py") as its argument
Then it exits 0 and its stdout, stripped, is "42"

Given the same shim file
When sys.executable, which has no distribution upfoo, runs the same
  program
Then it exits non-zero and its stderr contains
  "up:comp-foo needs upfoo installed, with one hotdocs.projects entry point"
```
