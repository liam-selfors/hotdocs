# R-SCENARIO-010

**R-SCENARIO-010** — With `rerun` true, `run_capability_gates` MUST run
  the capability's scenarios again and record the result whatever the
  committed record says (`D444`), a hit included. It then goes on exactly
  as on a miss (`R-SCENARIO-004`), `ModelRequiredError` before anything is run or
  written included. On a
  hit the returned `reason` is `rerun requested`; on a miss it is the
  check's.

  A scenario that failed may have failed because its test is wrong, so
  the committed test of every `generated-test` scenario whose entry in
  the committed record has `result` `fail` and no `"environment": true`
  is set aside: `R-SCENARIO-007`'s callable does not reuse it, even when
  its header is current, and calls `test-author`. The record is read for
  this whether or not it is a hit; when it cannot be read, no test is set
  aside. Every other scenario's test is reused or authored as
  `R-SCENARIO-007` says.
