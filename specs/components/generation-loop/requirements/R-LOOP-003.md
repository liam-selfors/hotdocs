# R-LOOP-003

**R-LOOP-003** — The first attempt's feedback MUST be the caller's
  `retry_feedback`, sorted and de-duplicated. Each later attempt's
  feedback MUST be requirement ids and then drift lines:

  - the ids are the sorted union of the previous attempt's feedback,
    without its drift lines, and its `failed_requirements`: the `covers`
    value of every criterion in its verification report whose `result` is
    `fail` and whose `failure_origin` is neither `"test"` nor
    `"environment"` (`D343`);
  - the drift lines are `interface drift: <finding>` for each of the
    `interface_drift_findings` of the previous attempt's verification
    report, in order (`D445`). They are never part of
    `failed_requirements`, and are not carried to the attempt after.

  A surface or generation failure adds no ids and no drift lines. Nothing
  else is ever passed as feedback: a drift finding names only the
  documented interface, which the generator sees, and the candidate's own
  signature, never a criterion or a test.
