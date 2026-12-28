# R-PROVCHECK-010

**R-PROVCHECK-010** — A miss `R-PROVCHECK-009` reports as `assets differ`
  or `drivers differ` MUST instead have `reason` `environment differs`
  (`D345`) exactly when, for each of `assets` and `drivers`, the
  manifest's list is as long as the current value and each entry is an
  object with the current entry's keys, equal to it in every key but
  `versions`, `lockfile_sha256` and `adapter_sha256`. A changed adapter
  is `hotdocs`' own machinery for running the asset or driver, like a new
  verifier, so its committed code is re-run under it, not regenerated;
  its `kind`, `path` or `name` and `definition_sha256` still match
  (`D395`). Any other difference keeps its reason:
  a manifest with no `drivers`, or `null`, compares as `[]`, so a
  component that declares a driver misses with `drivers differ`.
