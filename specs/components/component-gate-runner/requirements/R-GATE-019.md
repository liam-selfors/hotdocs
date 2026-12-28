# R-GATE-019

**R-GATE-019** — On a non-sealed short-circuiting hit that `R-GATE-012`
  and `R-GATE-020` let short-circuit, when the committed manifest's
  `indirect_code` differs from the `ProvenanceKey`'s as `R-TRACK-022`
  defines it, `run_component_gates` MUST NOT return the hit (`D462`).
  It writes the line `<id>: <cause>; running its committed tests` to
  `sys.stderr`, then calls
  `verify(component_id, repo_root, mutate=False)` with no judge and no
  test author. Then:

  - `overall` `"pass"`: it writes provenance once, from the committed
    manifest, its `verification_report` and scans unchanged, with the
    key's `indirect_code` and `testing_hash`, and returns `reverified`
    true and `miss_reason` `indirect dependency code differs`, calling
    nothing else;
  - at least one criterion `"fail"`, every failing one with
    `failure_origin` `"environment"`: `blocked` true, `block_reason`
    `"environment_failed"`, `miss_reason`
    `indirect dependency code differs: tests fail in this environment (<message>)`,
    `<message>` the first failing criterion's `failure_detail.message`
    (`unknown` when it has none), and no generation;
  - otherwise, with `reverify_only`: `blocked` true, `block_reason`
    `"reverify_refused"`, `miss_reason`
    `indirect dependency code differs: <n> tests fail`, or
    `indirect dependency code differs: interface drift found` when none
    is `"fail"`;
  - otherwise it writes `<id>: <n> tests fail after <dep> changed; regenerating`
    (`<dep>` as in `<cause>`, `the record predates indirect dependency hashes`
    in its place when it has none, and `interface drift found` in place of
    `<n> tests fail` when none is `"fail"`) to `sys.stderr` and, exactly as written, to
    `notes` after `check_provenance`'s, and proceeds exactly as a miss (`R-GATE-002`) with
    `miss_reason` `indirect dependency code differs`, without
    `R-GATE-011`'s re-verification.

  `<cause>` is exactly `R-TRACK-022`'s:
  `<dep>, reached through <path>, changed its code since the record`, or
  `the record predates indirect dependency hashes` when the manifest's
  `indirect_code` is absent or `null`. `<dep>` is the first slug met by
  a depth-first walk of `depends_on` from the target, each component's
  list of `comp-<slug>` ids in its `component.md` frontmatter order, that
  is a key of the key's `indirect_code` whose value differs from the
  manifest's or is absent there; a slug in neither map is walked through
  but is never `<dep>`. `<path>` is the slugs between the target and
  `<dep>` on that walk, joined by `, `. When only the manifest has the
  differing slug, `<dep>` is the first such slug in sorted order and
  `reached through <path>` reads `no longer reached`.

  Nothing it writes or deletes on a blocked path changes `gen/<slug>/`
  or `verification/<slug>/` (`R-GATE-013`).
