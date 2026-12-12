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
  `result` is `fail`, its `mutation_error` is `null`, and its
  `mutation_score` is below its `mutation_threshold`, both numbers. Such
  an attempt adds no feedback (`R-LOOP-003`), so another would repeat
  it.
  A `verification_failed` attempt that follows another
  `verification_failed` attempt ends the loop at once with `stop_reason`
  `repeated_failure` (`D433`) when both reports' failing criteria are the
  same and each says how it failed: the list of `[id, failure_detail]`
  of every criterion whose `result` is `fail`, in report order, is equal
  for the two, is not empty, and holds no absent or `null`
  `failure_detail`. Another attempt would get the same feedback and fail
  the same way.
