# R-MUT-006

**R-MUT-006** — `score` MUST drop, before any mutant runs, every Python
  site inside a matching copy of a shared block that the component does
  not own, exactly as `specs/architecture/shared-code.md` and
  `mutation-runs.md` state (`D427`), and report how many it dropped as
  `shared_sites_skipped`. It reads the blocks from the documents on
  `<repo_root>/specs/components/<slug>/interface/library.md`'s
  `Implements:` line. A copy that does not match, and every site of the
  block's owner, are mutated as usual.
