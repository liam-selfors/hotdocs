# R-GATE-008

**R-GATE-008** — On every non-sealed miss, the `on_attempt` callback MUST
  call `provenance-tracker`'s `write_attempt_record` once per attempt,
  passing that attempt's `GenerationResult`, its `VerificationReport` or
  `None`, and the provenance key's `spec_bundle_hash`. An exception from
  that call MUST NOT change this component's result. `attempts` in
  `ProvenanceInputs` is the number of entries in the loop's `attempts`
  list, so it always agrees with `attempt_history` (`D422`); the
  directory `write_attempt_record` writes to keeps every run's records
  and is never counted.
