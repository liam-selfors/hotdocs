# R-GATE-012

**R-GATE-012** — `run_component_gates` MUST take `reauthor`, a list of
  criterion ids or `None` (`D370`). On a non-sealed component, when
  `reauthor` is a non-empty list, a short-circuiting hit
  (`interface/data/ComponentPipelineResult.md`) MUST NOT short-circuit
  (`D436`): the run goes on exactly as if `check_provenance` had missed
  with the reason `"environment differs"`, so the committed code is
  re-verified (`R-GATE-011`). Whenever the run goes past the provenance
  check, on a miss for any `reason` or on such a hit, before any other
  call after it, it deletes
  `<repo_root>/verification/<slug>/generated-test/test_<id>.py` (`<id>`
  lowercased, `-` as `_`) for each id whose file exists, so the
  verification that follows (`R-GATE-011`'s too) authors them afresh.
  On a short-circuiting hit with `reauthor` `None` or `[]`, or for a
  sealed component, this rule deletes nothing (`R-GATE-015` still
  removes tests no criterion asks for).

  `main` MUST take `--reauthor` as `specs/architecture/generate-cli.md`
  says, passing its ids as that list, `None` when not given, and check it
  after every other usage check. Each usage error is exit `2`, with no
  dependency called:
  - an empty value or an empty entry: `--reauthor needs criterion ids`;
  - a sealed component (`sealed: true` in its `component.md`
    frontmatter): `--reauthor does not apply to sealed <component-id>`;
  - an id not matching `AC-[A-Za-z0-9-]+`, or with no file
    `specs/components/<slug>/acceptance/<id>.md` holding a line that,
    stripped, is `Kind: generated-test`:
    `<id> is not a generated-test criterion of <component-id>`.
