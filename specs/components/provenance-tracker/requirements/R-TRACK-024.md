# R-TRACK-024

**R-TRACK-024** — A non-sealed component whose `check_provenance`
  misses with reason `environment unavailable` MUST be judged as a hit
  would be, its result's `verification_report` and `license_scan`
  included, with `R-TRACK-023` applied to it (`D468`): that reason means
  everything about the record matched but its environment, which
  couldn't be read here. When it would then be run again under
  `R-TRACK-022`, it is not run, and it is not ready, with the one
  `not_ready_reasons` entry
  `<id>: environment unavailable (<environment_error>) — <cause>, and its tests can't run again here; run hotdocs verify again once the environment works`,
  `<cause>` as `R-TRACK-022` gives it. When it is ready, `notes` gets
  the entry
  `<id>: ready, environment not rechecked here (<environment_error>)`,
  one for each such component in scope order, after `R-TRACK-022`'s and
  `R-TRACK-023`'s notes. In both texts `unknown error` stands in for a
  missing or `null` `environment_error`, and the dash is U+2014 with one
  space on each side. This holds whether or not `rerun_on_env_drift` is
  true.
