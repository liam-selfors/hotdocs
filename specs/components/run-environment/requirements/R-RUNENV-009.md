# R-RUNENV-009

**R-RUNENV-009** — `containment()` MUST decide exactly as
  `specs/architecture/run-environment.md`'s "Containing a run" orders
  it, afresh on each call: `HOTDOCS_CONTAINED` equal to `1` first, then
  by `sys.platform` (`darwin`, or starting with `linux`) each tool found
  with `shutil.which` and probed with its own command and `/bin/true`
  (`/usr/bin/true` for `sandbox-exec`) under a 10-second limit, and
  otherwise not contained, with that section's `note`, writing the
  warning line to stderr exactly once on each call that finds the run
  not contained, and nothing otherwise (`D459`).
