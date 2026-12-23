# R-PROVCHECK-016

**R-PROVCHECK-016** — A miss whose reason would be `spec_bundle_hash
  differs` MUST instead have `reason` `depends_on changed` (`D454`) when
  the recorded `depends_on` set differs from the current one, the ids in
  the frontmatter `depends_on` of
  `<repo_root>/specs/components/<slug>/component.md` read with
  `yaml.safe_load` (none when absent). This check comes before
  `R-PROVCHECK-012`'s. The recorded set is the manifest's `depends_on`
  when it has that key. Otherwise it is the `depends_on` of
  `git show C:specs/components/<slug>/component.md` (its frontmatter, the
  text between the first two `---` lines), `C` the commit
  `R-PROVCHECK-012` names: the last commit of
  `gen/<slug>/.provenance.json` (`git log -1 --format=%H -- <that
  path>`), used only when that file is tracked and unmodified. In a
  shallow repository a boundary commit's parents are missing, so it
  cannot be taken for the commit that recorded the manifest: when `C`'s
  full hash is a line of the file `git rev-parse --git-path shallow`
  names (relative to `repo_root`; no such file means no boundary), the
  recorded set read at `C` counts only when it differs from the current
  one, and otherwise the comparison cannot be made, with `<why>`
  `history before <C> not available (shallow clone)`. When the recorded
  set cannot be read the reason is unchanged, and `notes` is `["couldn't compare depends_on: <why>"]`,
  `<why>` being `not a git repository`, `manifest not committed` (not
  tracked, or modified in the working tree), or `spec not available at
  <C>` (`git show` fails, as in a shallow clone), `<C>` its first 8 hex
  digits. In every other case `notes` is `[]`.
