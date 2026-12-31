# AC-MUT-025

Covers: R-MUT-007
Kind: generated-test

The scenario calls `score` with `HOTDOCS_CONTAINED` set to `1` and
`HOTDOCS_MUTATION_JOBS` set to `1`. `<repo_root>/gen/run-environment/run_environment.py`
is a stand-in that loads the tool's real `run_environment.py` by path
(as `testing.md` says), copies every public name of it into its own
namespace, and defines `kill_tree(pid)` to append `<pid>` and a newline
to `<repo_root>/kill_tree.log` and then call the real one. `score`
loads this stand-in, since `repo_root` is searched first.

```gherkin
Given gen/qux/qux.py exactly "def a(x):\n    return x + 1\n" and one
  test asserting qux.a(1) == 2
When score is called with it
Then mutants is 1, killed is 1, and kill_tree.log does not exist or is
  empty: every run ended by itself

Given gen/qux/qux.py exactly "def n():\n    return 1 + 1\n" and one
  test whose body sleeps 1 second when qux.n() == 2 and otherwise
  sleeps 600 seconds
When score is called with it
Then killed is 1 and kill_tree.log holds one line, or two when the
  mutant was run once more alone on a loaded machine (`R-MUT-008`):
  only the mutant's runs, ended by their limit, were given to kill_tree
```
