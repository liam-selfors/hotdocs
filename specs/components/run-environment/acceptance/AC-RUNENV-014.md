# AC-RUNENV-014

Covers: R-RUNENV-008
Kind: generated-test

The module's `containment` is replaced by a function returning an
object whose `prefix(writable=None)` returns `[sys.executable, <log>]`,
`<log>` a script outside `repo_root` that appends to a log file one
JSON line holding its arguments and its environment's
`HOTDOCS_CONTAINED`, then runs its arguments with `subprocess.run` and
exits with that return code.

```gherkin
Given specs/components/foo/acceptance/fixtures/helper.py holding
  "VALUE = 2\n"
When env = prepare("comp-foo", repo_root) is called
Then env.ok is true, and the log holds exactly one line, whose
  arguments (everything after the prefix) begin with env.interpreter
  followed by "-B", and whose HOTDOCS_CONTAINED is "1"
```
