# AC-MUT-016

Covers: R-MUT-010
Kind: generated-test

Each scenario uses `run-environment.md`'s stand-in tools. Where no tool
is found, the test file appends `os.getcwd()` and a newline to a log
file outside repo_root, whose absolute path the test writes into it.

```gherkin
Given qux.py defining a(x) returning x + 1, one test asserting
  qux.a(1) == 2 and os.environ["HOTDOCS_CONTAINED"] == "1", and the
  stand-in sandbox-exec
When score is called with that test
Then mutation_score is 1.0, containment is "contained by sandbox-exec",
  and every log line that holds "(deny file-write*)" has a cwd= that ends
  "/gen/qux" and holds "(subpath \"" followed by that cwd without
  "/gen/qux", which is not under repo_root; at least one line does

Given qux.py defining stop(p), whose body is os.kill(p, 9) on its own
  line, then a(x) returning x + 1 and b(x) returning x * 3, one test
  asserting qux.a(1) == 2 and qux.b(2) == 6, HOTDOCS_MUTATION_JOBS "2",
  and no tool found
When score is called with that test
Then mutants is 2, killed is 2, signal_sites_skipped is 0, containment
  starts with "not contained:", and every run's working directory is the
  same one directory

Given qux.py defining tidy(ps), whose body is "for p in ps:" then
  "    if p > 0:" then "        stop(p)", stop(p) whose body is
  os.kill(p, 9), and a(x) returning x + 1, one test asserting
  qux.a(1) == 2, and no tool found
When score is called with that test
Then signal_sites_skipped is 1, mutants is 1, and no survivor names the
  line of p > 0

Given HOTDOCS_CONTAINED set to "1", qux.py defining a(x) returning
  x + 1, b(x) returning x * 3 and c(x) returning x - 2, one test
  asserting all three and appending os.getcwd() to the log,
  HOTDOCS_MUTATION_JOBS "2", and no stand-in on PATH
When score is called with that test
Then mutants is 3, killed is 3, containment is "contained by the
  caller", and every run's working directory is the same one directory
```
