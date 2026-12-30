# R-LOOP-007

**R-LOOP-007** — After each `verification_failed` attempt but the first,
  the loop MUST find every `generated-test` criterion whose `result` was
  `fail` with `failure_origin` `"implementation"` in both this attempt's
  report and the previous one's, and whose test file,
  `<repo_root>/verification/<slug>/generated-test/test_<id>.py` (`<id>`
  the criterion id lowercased, hyphens as underscores), had the same
  SHA-256 after both attempts. When fewer than `max_attempts`
  attempts have run and `R-LOOP-004` does not end the loop with
  `environment` or `mutation`, it MUST
  delete each such file, so the next attempt authors the test again, at most
  once per criterion per run, and list the deleted criteria's ids,
  sorted, as this attempt's `reauthored_tests`; otherwise that list is
  `[]` (`specs/architecture/test-reuse.md`, `D341`). Two attempts count
  as two candidates whatever files they generated: the loop never
  compares them. Reading these test files and deleting them is the one
  exception to the interface's rule that `run_attempts` reads nothing
  else from `repo_root` and writes nothing under it.
