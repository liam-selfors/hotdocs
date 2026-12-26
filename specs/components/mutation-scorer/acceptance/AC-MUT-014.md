# AC-MUT-014

Covers: R-MUT-009
Kind: generated-test

`HOME_TMP` is a fresh directory outside `repo_root` that the test makes
after calling `prepare`. Only for the `score` call, the test sets the
environment variables `TMPDIR` to it and `HOTDOCS_MUTATION_JOBS` to `1`,
and `tempfile.tempdir` to `None` so the scorer's process reads `TMPDIR`
again; it restores all three before calling the environment's
`close()`.

```gherkin
Given qux.py defining a(x) returning x + 1, and one test that writes
  tempfile.gettempdir() to a log file outside repo_root, calls
  tempfile.mkdtemp() five times without removing them, and asserts
  qux.a(1) == 2
When score is called with that test
Then mutation_score is 1.0, no logged directory is HOME_TMP, the logged
  directories are pairwise distinct, none of them exists after score
  returns, and HOME_TMP holds no entry once score has returned: what
  each run made in its temporary folder was removed with it
