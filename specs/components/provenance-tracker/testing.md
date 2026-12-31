Uses: `specs/architecture/stand-in-shapes.md`

# Testing provenance-tracker

**A corpus.** A component is `specs/components/<slug>/component.md` with
frontmatter `id: comp-<slug>` and `realizes: [P-FOO]` (a YAML list,
absent for none). A capability needs no file of its own.

**Stand-ins** are modules at `<repo_root>/gen/<slug>/<module>.py`,
`<module>` the slug with `-` as `_`, such as
`gen/provenance-checker/provenance_checker.py` and
`gen/impact-analyzer/impact_analyzer.py`. They record calls outside
`repo_root`.

- A provenance-checker stand-in's `current_sealed_key` returns `None`
  and its `current_provenance_key` a key, unless a criterion says
  otherwise. A **passing hit** is `check_provenance` returning a hit,
  both as `stand-in-shapes.md` gives them; so are a miss, and a
  verifier-orchestrator, license-scanner or secret-scanner stand-in's
  result (V, L and S). A component has a `gen/<slug>/.provenance.json`
  only when a criterion plants one. Without one, and without a
  `testing.md`, `R-TRACK-022` and `R-TRACK-023` change nothing for a
  key whose `indirect_code` is `{}`.
- `current_provenance_key` returns an object with the key's fields as
  attributes, never a dict. `check_provenance`'s result may be a dict or
  such an object; a field a criterion calls missing is left out of it.
- Without `--changed`, `main` passes `changed_ids` as `None` or not at
  all: a test accepts both. A `check_readiness` replacement returns a dict
  with every `VerifyReport` field.
- A criterion that needs an `AttemptRecord` writes the JSON file itself.
- A component whose miss has any `reason` but `environment differs` or
  `environment unavailable` is never run again, so a criterion about one
  plants no verifier-orchestrator stand-in.
- `AC-TRACK-007` imports `duckdb`, which is pinned in `requirements.txt`,
  and never skips without it.
- A `generation_result` a test passes to `write_attempt_record` is a dict
  with the fields and values of the loop result's `generation_result`, its
  `component_id` the criterion's, and a `verification_report` is V.
- `impact-analyzer`'s report and its entries are read with dual
  dict-or-attribute access, so a stand-in may return dicts.
- An impact-analyzer stand-in's `compute_blast_radius` takes the
  documented parameters and returns `{"impacted": [{"component_id":
  "comp-foo", "reason": "direct", "via": None}],
  "precondition_error": None}` with the ids a criterion names.
- With no `changed_ids`, `impact-analyzer` is never loaded.
- `component-gate-runner` is never loaded: a criterion that checks it
  plants `gen/component-gate-runner/component_gate_runner.py`, whose
  module body appends a line to a file outside `repo_root`, and asserts
  that file is never written.
