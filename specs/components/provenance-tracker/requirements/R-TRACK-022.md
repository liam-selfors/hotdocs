# R-TRACK-022

**R-TRACK-022** — A non-sealed component whose `check_provenance` hits,
  that `R-TRACK-023` leaves ready, and whose committed manifest
  `gen/<slug>/.provenance.json` has an `indirect_code` that differs from
  its `ProvenanceKey`'s MUST be run again by `verifier-orchestrator`'s
  `verify(component_id, repo_root, mutate=False)`, with no judge and no
  test author, so no model is called (`D462`). A manifest whose
  `indirect_code` is absent or `null` differs exactly when the key's is
  not empty. When they are equal (both `{}` included), this rule loads
  and calls nothing and adds nothing. Its `components` entry is the `ProvenanceCheckResult`'s
  fields plus `rerun`, `{"verification_report": <the report>}`.

  It is ready exactly when the report's `overall` is `"pass"`. When
  any criterion's `result` there is `"skipped"`, it then adds the
  `notes` entry
  `<id>: ready on a rerun of its committed tests; <k> criteria that need a model were not run (D437)`,
  `<k>` that count. Otherwise it adds exactly one `not_ready_reasons`
  entry:

  - when at least one criterion is `"fail"` and every failing one has
    `failure_origin` `"environment"`:
    `<id>: <n> tests fail in this environment (<message>) — fix the environment and run hotdocs verify again`,
    `<message>` the first failing criterion's `failure_detail.message`
    (`unknown` when it has none);
  - when at least one criterion is `"fail"`:
    `<id>: <n> tests fail; <cause> — hotdocs generate --reverify-only <id> settles it once they pass`;
  - when none is `"fail"` (only the interface drift check failed):
    `<id>: interface drift found; <cause> — hotdocs generate <id> regenerates it`.

  `<n>` is the number of criteria whose `result` is `"fail"`. `<cause>`
  is `<dep>, reached through <path>, changed its code since the record`,
  or `the record predates indirect dependency hashes` when the manifest's
  `indirect_code` is absent or `null`. `<dep>` is the first slug met by
  a depth-first walk of `depends_on` from the target, each component's
  list of `comp-<slug>` ids in its `component.md` frontmatter order, that
  is a key of the `ProvenanceKey`'s `indirect_code` whose value differs
  from the manifest's or is absent there; a slug that is a key of
  neither map, such as a direct dependency, is walked through but is
  never `<dep>`; `<path>` is the slugs between
  the target and `<dep>` on that walk, joined by `, `. When only the
  manifest has the differing slug, `<dep>` is the first such slug in
  sorted order and `reached through <path>` reads `no longer reached`.

  Nothing is recorded (`D437`). A sealed component is never run again
  under this rule. When at least one component this rule ran again was
  found ready and its manifest's `indirect_code` is absent or `null`,
  `notes` ends with
  `<m> records predate indirect dependency hashes; hotdocs generate --reverify-only --all-stale refreshes them without a model`,
  `<m>` that count; a component not run again is never in it.
  `verifier-orchestrator` is loaded lazily (`D98`).
