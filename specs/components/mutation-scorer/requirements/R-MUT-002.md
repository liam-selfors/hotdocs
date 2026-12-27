# R-MUT-002

**R-MUT-002** — The mutants MUST be exactly `mutation-runs.md`'s sites,
  in its order: the `python` adapter's `strength_sites` over the copy,
  then each declared asset's in declaration order, each applied alone
  with its adapter's `apply_site` and the copy restored after it as
  `mutation-runs.md`'s "Restoring the copy" states (`D458`). Before each
  of a mutant's runs it MUST be applied again, and right before each it
  MUST be checked in place, as "A mutant is in place for each of its
  runs" states (`D461`): when it is not, no further run starts,
  `mutation_score` is `null` and `mutation_error` is
  `mutant not in place before a run: <description>`. A
  mutant is killed when one of its runs exits nonzero or it times out
  twice (`R-MUT-008`); the score
  is killed over mutants, one score for the component, never an average
  (`D124`). Each mutant not killed has its site's `description` listed
  in `survivors`, in site order (`D427`). The sites were calibrated against the bar, so a
  regeneration MUST NOT change them.
