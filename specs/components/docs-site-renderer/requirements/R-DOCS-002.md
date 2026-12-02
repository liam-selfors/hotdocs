# R-DOCS-002

**R-DOCS-002** — For each component node, the detail view MUST show:
  rendered `component.md`/`requirements/`/`interface/`/`acceptance/`/
  `constraints.md` content; its `R-id` list with live status (its
  `verification`'s `requirement_results`, R-id to `"pass"` or `"fail"`);
  acceptance criteria broken out by `kind` with verification result,
  one row per entry of its `verification`'s `criteria`, each entry
  `{"id": <AC-id>, "covers": <R-id>, "kind": <kind>, "result": "pass" |
  "fail" | "skipped"}` (`VerificationReport`), showing its `id` and
  `result` whether or not an acceptance document for it exists; provenance (model pin, prompt
  version, last cold-regen timestamp, freshness relative to
  `notes/initial-ideas.md`'s own D1); size vs. that file's own D2 caps,
  in one `<span class="size tone-<tone>">` element, `<tone>` the tone
  `specs/architecture/visual-style.md` "Tones" maps its `size_status`
  to, the detail page's only element carrying a `tone-` class; `sealed`/pinned-override exemption status; owners —
  that file's own D9's enumerated list, minus the verification-toggle item
  D9 originally specified (`cross_model_divergence_check`/`fallback_standby_build`),
  since this build has no repo-wide toggles to display (see
  `notes/initial-ideas.md`'s Future Enhancements section) — nothing else
  added, nothing else dropped.
