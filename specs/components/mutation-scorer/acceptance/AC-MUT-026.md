# AC-MUT-026

Covers: R-MUT-011
Kind: generated-test

`gen/qux/qux.py` is exactly `def n():\n    return 1 + 1\n`. The one
test file holds `test_wait()`: when `qux.n() == 2` it sleeps 3 seconds,
so its baseline limit is at least 30 seconds; otherwise it writes
`os.getpid()` to the file named by the environment variable
`QUX_PID_FILE`, which the test sets to a path outside `repo_root`, and
sleeps 600 seconds. A runner process, started with
`start_new_session=True`, with `HOTDOCS_CONTAINED` set to `1` and
`HOTDOCS_MUTATION_JOBS` set to `2`, prepares the environment and calls
`score` with that test.

```gherkin
Given the runner has started
When the pid file appears, within 120 seconds, and SIGINT is then sent
  to the runner's process only
Then the runner exits within 15 seconds of the signal, and the process
  whose id the pid file holds is no longer running 15 seconds after the
  signal, well before its limit would have ended it
```
