# R-GATE-020

**R-GATE-020** — On a non-sealed short-circuiting hit that `R-GATE-012`
  lets short-circuit, when the committed manifest's `testing_hash`
  is a string that differs from the `ProvenanceKey`'s, or is absent or `null` while
  `specs/components/<slug>/testing.md` exists, `run_component_gates`
  MUST call `spec-bundle-assembler`'s `criterion_headers(component_id,
  repo_root)` once (`D465`). The criteria checked are that dict's keys;
  one is stale when its committed test
  `verification/<slug>/generated-test/test_<id>.py` (`<id>` lowercased,
  `-` as `_`) is missing or its first line, without its line ending,
  differs from the header given, exactly as `provenance-tracker` decides
  (`R-TRACK-023`). Then:

  - none stale: it goes on to `R-GATE-019`. When `R-GATE-019` would
    return the hit (the manifest's `indirect_code` equal to the key's), it instead writes provenance once from the
    committed manifest, everything else unchanged, with the key's
    `testing_hash` and `indirect_code`, and returns `reverified` true
    and `miss_reason` `testing hash differs`;
  - some stale, with `reverify_only`: `blocked` true, `block_reason`
    `"reverify_refused"`, `miss_reason` `tests stale: <ids>`, `<ids>`
    sorted and joined by `, `, and `verify` never called;
  - some stale otherwise: it writes
    `<id>: tests stale (<ids>): testing.md or a file on its Uses: line changed since the record; authoring them again`
    to `sys.stderr`, and the committed code is re-verified as
    `R-GATE-011` says, with `make_closures`' judge and test author.
    No test file is deleted first: `test-supply` replaces each stale
    test only once its new test passes its probe (`R-SUPPLY-002`), so a
    failure or an interruption leaves the old file in place. When the
    re-verification passes, the result is `R-GATE-011`'s with
    `miss_reason` `tests stale: <ids>`. When it fails and every failing
    criterion has `failure_origin` `"environment"`, the result is
    `R-GATE-019`'s `environment_failed`, `miss_reason`
    `tests stale: <ids>: tests fail in this environment (<message>)`.
    When it fails otherwise, it writes
    `<id>: freshly authored tests fail against the committed code: <fresh>; regenerating`
    to `sys.stderr` and, exactly as written, to `notes` after
    `check_provenance`'s, `<fresh>` the failing criteria
    among the stale ones, sorted and joined by `, `, followed by
    `; committed tests failing too: <others>` when other criteria
    failed, and proceeds exactly as a miss (`R-GATE-002`) with
    `miss_reason` `tests stale: <ids>`; the new tests stay.
