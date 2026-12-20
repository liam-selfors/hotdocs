# R-ASSEMBLE-005

**R-ASSEMBLE-005** — Assembly, by `assemble` and by
  `assemble_criterion` alike (`D438`), MUST fail (refuse to produce a
  bundle, raising `PreconditionFailure`, not returning a partial one) if
  `spec-linter` reports a hard-fail finding in what the target's bundle
  is built from (`D425`): a finding whose `file` is under the target's
  or one of its transitive dependencies' `specs/components/<slug>/`, is
  `specs/glossary.md`, is under `specs/architecture/`, is
  `SPEC_GUIDELINES.md`, or is empty or `None` (a finding about the whole
  corpus). A hard-fail finding in any other component's directory, or in
  a decision record, does not stop the target's assembly. The message is
  `corpus is not lint-clean: <file>:<line>: <rule_id>: <message>` for
  the first such finding in the linter's order, followed by
  ` (and <n> more)` when there are others.
