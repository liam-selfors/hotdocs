# R-LOOP-004

**R-LOOP-004** — The loop MUST stop at the first `passed` attempt, with
  `passed` true and `stop_reason` `passed`, or after `max_attempts`
  attempts, with `stop_reason` `max_attempts`. On a pass in single mode
  it MUST call `generator`'s `commit_cache` with that attempt's result,
  the very object `generate` returned; in agentic mode, and on any
  failure, it never does. A `surface_failed` or `verification_failed`
  attempt MUST be followed by another while fewer than `max_attempts`
  have run, even when it added no feedback ids — except that a
  `verification_failed` attempt whose report has any criterion with
  `failure_origin` `"environment"`, or a `generation_failed` attempt
  whose category is `environment`, ends the loop at once with
  `stop_reason` `environment` (`D343`), and a `verification_failed`
  attempt that failed only the mutation gate ends it at once with
  `stop_reason` `mutation` (`D422`): its report has no criterion whose
  `result` is `fail` and no `interface_drift_findings`, its
  `mutation_error` is `null`, and its
  `mutation_score` is below its `mutation_threshold`, both numbers. Such
  an attempt adds no feedback (`R-LOOP-003`), so another would repeat
  it. An attempt that ends the loop with `environment` still lists, in
  `failed_requirements`, the `covers` values of its failed criteria whose
  `failure_origin` is neither `"environment"` nor `"test"`.
  A `verification_failed` attempt that follows another
  `verification_failed` attempt is a repeat (`D433`) when both reports
  failed the same way and say how: the list of `[id, failure_detail]` of
  every criterion whose `result` is `fail`, in report order, and
  `interface_drift_findings` (`D445`) are each equal for the two, are
  not both empty, and no `failure_detail` in the list is absent or
  `null`. A repeat ends the loop at once with `stop_reason`
  `repeated_failure`: another attempt would get the same feedback and
  fail the same way. There is one exception (`D470`): when fewer than
  `max_attempts` attempts have run and `R-LOOP-007` deletes at least one
  test file after this attempt, another attempt follows. `R-LOOP-007`
  deletes only when another attempt may follow, never after the last
  allowed one, and only the file of a `generated-test` criterion that
  failed with `failure_origin` `"implementation"` in this attempt and the
  one before, its bytes the same after both, at most once per criterion
  per run whatever is written there later; the attempt lists those
  criteria's ids in `reauthored_tests`. So a repeat after that rewrite
  ends the loop. Reading and deleting these files is the one exception to
  the interface's rule that `run_attempts` reads nothing else from
  `repo_root` and writes nothing under it. When the last allowed attempt is a repeat,
  `stop_reason` is `repeated_failure`, not `max_attempts`.
