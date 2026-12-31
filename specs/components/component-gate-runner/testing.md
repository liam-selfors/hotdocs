Uses: `specs/architecture/stand-in-shapes.md`

# Testing component-gate-runner

## Stand-ins

Every criterion fakes every dependency: a stand-in at
`<repo_root>/gen/<slug>/<module>.py` (`provenance-checker/provenance_checker.py`,
`spec-bundle-assembler/spec_bundle_assembler.py`,
`generation-loop/generation_loop.py`,
`provenance-tracker/provenance_tracker.py`,
`verifier-orchestrator/verifier_orchestrator.py`,
`license-scanner/license_scanner.py`, `secret-scanner/secret_scanner.py`,
`provenance-writer/provenance_writer.py`,
`spec-reviewer/spec_reviewer.py`) providing the names
`interface/library.md` lists and recording each call, with its
arguments, to a file; tests assert on call order, arguments and the
returned `ComponentPipelineResult`. A stand-in may return plain dicts; a
`run_attempts` stand-in returns `stand-in-shapes.md`'s loop result
and calls `on_attempt` only when its test says so. When a criterion's
last attempt has any `outcome` but `"passed"`, that result has `passed`
`False` and, unless the criterion gives one, `stop_reason`
`"max_attempts"`. `assemble` returns a dict, and a `PreconditionFailure`
is a class of that name the stand-in defines. Unless a criterion
says otherwise, the results of `current_provenance_key`,
`check_provenance`, `verify` and both scans have every field
`stand-in-shapes.md` gives them, `current_sealed_key` returns `None` and
`open_contradictions` returns `[]`, `criterion_headers` returns `{}`, and a miss's `check_provenance`
result has `reason` `"no manifest"` and `code_changes` `[]`, so a miss
is never re-verified (`R-GATE-011`) and goes on to `assemble`. A CLI test's
`repo_root` also holds `specs/components/<slug>/component.md`
(`specs/architecture/generate-cli.md`). An acceptance file `<id>.md`
needs only the line `Kind: generated-test` for `R-GATE-015` to keep its
test.

## The committed manifest

A criterion that names it (`AC-GATE-011`, `AC-GATE-013`,
`AC-GATE-021`, `AC-GATE-022`, `AC-GATE-026`, `AC-GATE-027`,
`AC-GATE-028`, `AC-GATE-029`)
writes `<repo_root>/gen/foo/.provenance.json` (`AC-GATE-023`, `AC-GATE-030`: at
`gen/bar/`), and nothing else, holding
model_pin "m0", prompt_version "v9", retry_feedback null, attempts 2,
attempt_history [{"number": 1, "outcome": "passed"}] and generation
{"mode": "agentic", "generator_version": "g@1", "transcript_sha256":
null, "turns": 4, "tool_calls": 7, "isolation": "seatbelt"}. It has no `indirect_code` or `testing_hash`
key unless the criterion adds one. Any other criterion has no such file,
which on a hit counts as both absent.

No criterion but `AC-GATE-027` has a `specs/components/foo/testing.md`.
So with the key's default `indirect_code` `{}`, a short-circuiting hit is returned as it is, with or without the
committed manifest: neither `R-GATE-019` nor `R-GATE-020` applies, no
dependency is called after `check_provenance`, `provenance_hit` is true
and `reverified` false.
