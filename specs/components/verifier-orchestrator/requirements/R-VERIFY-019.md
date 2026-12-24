# R-VERIFY-019

**R-VERIFY-019** — Every failed `compiled` or `generated-test` criterion
  MUST carry `failure_origin`: `"test"` when `test-supply` supplied no
  sound test (`R-VERIFY-002`), or when its file is among
  `mutation-scorer`'s `faulty_tests`, its result then `fail` with
  `failure_detail.message` `test fails in the mutation sandbox: ` followed
  by its `faulty_output` entry (`D458`), and its
  committed test discarded with `test-supply`'s `discard`
  (`specs/architecture/mutation-runs.md`, "Faulty tests"), or when its
  failure message contains `DriverMisuse: `, a test reading a member its
  test driver does not have (`D399`), its committed test then discarded
  the same way so the next attempt writes it again;
  `"environment"` as `R-VERIFY-020` and `R-VERIFY-021` state; else `"implementation"`.
