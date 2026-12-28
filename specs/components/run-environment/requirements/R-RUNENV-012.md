# R-RUNENV-012

**R-RUNENV-012** — `kill_tree` and `end_marked` MUST end exactly the
  processes `interface/library.md` gives, listing processes with
  `/bin/ps` on macOS and from `/proc` on Linux, and MUST NOT raise
  (`D428`, `D459`).
  Neither MUST ever signal a process id of 1 or less: `kill_tree`
  given one signals nothing, and such an id met anywhere else is
  skipped (`D469`).
